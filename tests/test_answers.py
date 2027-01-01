import json
from importlib.resources import files

import pytest
from jsonschema import Draft202012Validator

from quality_lab.generation import answers
from quality_lab.generation.budget import Budget, BudgetExceeded, cost_eur, highest_cost
from quality_lab.generation.llm import LLMError, Reply, read_key
from quality_lab.generation.prompt import parse

PASSAGES = [{"passage_id": "P1", "title": "Carte", "section": "Prix", "text": "Le timbre coûte 25 €."},
            {"passage_id": "P2", "title": "Bail", "text": "Le préavis est d'un mois."}]
GOOD = json.dumps({"action": "answer", "text": "25 €.", "cited_passage_ids": ["P1"]})


class FakeLLM:
    model, usd_per_mtok, max_tokens = "fake", (4.0, 20.0), 1000

    def __init__(self, *replies):
        self.replies, self.calls = list(replies), 0

    def complete(self, system, user, schema):
        self.calls += 1
        reply = self.replies.pop(0) if self.replies else GOOD
        if isinstance(reply, Exception):
            raise reply
        return reply if isinstance(reply, Reply) else Reply(reply, 100, 50)


class FakeSearch:
    def search(self, question, limit):
        return [{"passage_id": p["passage_id"], "score": 1.0} for p in PASSAGES][:limit]


@pytest.fixture
def lab(tmp_path, monkeypatch):
    (tmp_path / "runs").mkdir()
    monkeypatch.setattr(answers, "get_runtime_root", lambda: tmp_path)
    monkeypatch.setattr(answers, "get_runs_dir", lambda: tmp_path / "runs")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)
    config = {"schema_version": "1.0", "external_enabled": True, "budget_eur": 5,
              "model": "claude-opus-5-6", "effort": "low", "max_tokens": 1000,
              "timeout_s": 10, "passages_per_question": 2}
    rows = [{"case_id": f"Q{i}", "split": "test" if i == 4 else "dev",
             "query_reference": "Quel prix ?"} for i in range(1, 5)]
    write_lines(tmp_path / "questions.jsonl", rows)
    write_lines(tmp_path / "passages.jsonl", PASSAGES)

    def run(llm=None, changes=None, **options):
        (tmp_path / "config.json").write_text(json.dumps({**config, **(changes or {})}))
        code = answers.run_answers(tmp_path / "config.json", tmp_path / "questions.jsonl",
                                   tmp_path / "passages.jsonl", llm=llm, search=FakeSearch(), **options)
        folders = list((tmp_path / "runs").iterdir())
        if not folders:
            return code, None, []
        lines = (folders[0] / "predictions.jsonl").read_text(encoding="utf-8").splitlines()
        return code, json.loads((folders[0] / "run.json").read_text()), [json.loads(l) for l in lines]
    run.root = tmp_path
    return run


def write_lines(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")


def check(name, value):
    text = files("quality_lab.data").joinpath(f"schemas/{name}.schema.json").read_text(encoding="utf-8")
    Draft202012Validator(json.loads(text)).validate(value)


def test_complete_run_follows_the_contract_and_skips_test_questions(lab):
    code, run, predictions = lab(FakeLLM())
    assert code == 0 and run["status"] == "completed"
    assert [p["case_id"] for p in predictions] == ["Q1", "Q2", "Q3"]
    check("run", run)
    for p in predictions:
        check("predictions", p)
    assert predictions[0]["parsed_output"]["cited_passage_ids"] == ["P1"]
    assert predictions[0]["usage"]["cost_eur"] == pytest.approx((100 * 4 + 50 * 20) / 1e6 * 1.19)
    assert run["config"]["prompt_version"] == "v1"


@pytest.mark.parametrize("text, code", [
    ("not json", "invalid_json"), ("[]", "invalid_schema"),
    ('{"action":"guess","text":"x","cited_passage_ids":[]}', "invalid_schema"),
    ('{"action":"answer","text":" ","cited_passage_ids":["P1"]}', "invalid_schema"),
    ('{"action":"answer","text":"x","cited_passage_ids":[1]}', "invalid_schema"),
    ('{"action":"answer","text":"x","cited_passage_ids":["P9"]}', "unknown_citation"),
    ('{"action":"answer","text":"x","cited_passage_ids":[]}', "missing_citation"),
    ('{"action":"abstain","text":"Je ne sais pas.","cited_passage_ids":[]}', None)])
def test_answer_check(text, code):
    parsed, found = parse(text, PASSAGES)
    assert found == code and (parsed is None) == (code is not None)


def test_failures_are_recorded_and_the_run_goes_on(lab):
    llm = FakeLLM(LLMError("timeout", status="timeout", billed=True),
                  Reply("{", 100, 1000, "truncated"), GOOD)
    code, run, predictions = lab(llm)
    assert code == 2 and run["status"] == "partial"
    assert [(p["status"], p["error_code"]) for p in predictions] == [
        ("timeout", "timeout"), ("invalid_output", "truncated"), ("success", None)]
    for p in predictions:
        check("predictions", p)
    # The timeout may have been billed: its highest cost stays in the ledger.
    assert predictions[0]["usage"]["cost_eur"] > cost_eur((4, 20), 0, 1000)
    total = sum(p["usage"]["cost_eur"] for p in predictions)
    assert Budget(lab.root / "spending.jsonl", 5).spent() == pytest.approx(total)


def test_a_fatal_error_stops_the_calls_and_costs_nothing(lab):
    llm = FakeLLM(LLMError("http_401", fatal=True))
    code, run, predictions = lab(llm)
    assert llm.calls == 1 and run["status"] == "failed" and code == 2
    assert [p["status"] for p in predictions] == ["inference_error", "skipped", "skipped"]
    assert Budget(lab.root / "spending.jsonl", 5).spent() == 0


def test_no_call_once_the_cap_could_be_passed(lab):
    (lab.root / "spending.jsonl").write_text('{"id": "earlier run", "eur": 4.99}\n')
    llm = FakeLLM()
    _, _, predictions = lab(llm)
    assert llm.calls == 0
    assert {p["error_code"] for p in predictions} == {"budget_exceeded"}


@pytest.mark.parametrize("line", ["{broken", '{"id": "a", "eur": -3}', '{"id": "a", "eur": NaN}'])
def test_a_damaged_ledger_prevents_every_call(lab, line):
    (lab.root / "spending.jsonl").write_text(line + "\n")
    llm = FakeLLM()
    with pytest.raises(ValueError):
        lab(llm)
    assert llm.calls == 0 and not list((lab.root / "runs").iterdir())


def test_a_crash_keeps_the_reserved_cost(tmp_path):
    path = tmp_path / "spending.jsonl"
    Budget(path, 1).reserve(0.6)
    with pytest.raises(BudgetExceeded):
        Budget(path, 1).reserve(0.6)


def test_highest_cost_is_above_any_real_cost():
    text = "é€" * 50
    assert highest_cost(FakeLLM(), text) >= cost_eur((4, 20), len(text.encode()), 1000)


@pytest.mark.parametrize("changes", [
    {"budget_eur": 50}, {"external_enabled": False}, {"model": "unknown"}, {"max_tokens": 0}])
def test_unsafe_configuration_is_refused(lab, changes):
    with pytest.raises(ValueError):
        lab(FakeLLM(), changes)


def test_without_a_key_nothing_runs_and_the_estimate_is_free(lab, capsys):
    assert lab()[0] == 2
    assert "api_key_missing" in capsys.readouterr().out
    assert lab(estimate=True)[0] == 0
    assert json.loads(capsys.readouterr().out)["questions"] == 3
    assert not (lab.root / "spending.jsonl").exists()


def test_a_zero_budget_refuses_a_paid_model(lab):
    paid = FakeLLM()
    _, _, predictions = lab(paid, {"budget_eur": 0})
    assert paid.calls == 0 and {p["error_code"] for p in predictions} == {"budget_exceeded"}


def test_a_free_model_runs_with_a_zero_budget(lab):
    free = FakeLLM()
    free.usd_per_mtok = (0.0, 0.0)
    (lab.root / "spending.jsonl").write_text('{"id": "earlier paid run", "eur": 1}\n')
    code, run, predictions = lab(free, {"budget_eur": 0})
    assert code == 0 and run["cost_status"] == "external-free-plan"
    assert sum(p["usage"]["cost_eur"] for p in predictions) == 0


def test_key_from_environment_or_file(tmp_path, monkeypatch):
    monkeypatch.delenv("SOME_KEY", raising=False)
    path = tmp_path / ".env"
    assert read_key("SOME_KEY", path) is None
    path.write_text("# note\nSOME_KEY=\n")
    assert read_key("SOME_KEY", path) is None
    path.write_text('OTHER=x\nSOME_KEY = "from-file"\n', encoding="utf-8-sig")
    assert read_key("SOME_KEY", path) == "from-file"
    monkeypatch.setenv("SOME_KEY", "from-environment\n")
    assert read_key("SOME_KEY", path) == "from-environment"
