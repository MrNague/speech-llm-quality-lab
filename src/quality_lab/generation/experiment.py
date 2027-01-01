"""T11: answer each question typed and spoken, with the three search methods.

The free plan of the provider allows a limited number of calls per day, so a run can stop
and continue later with the same run id. The list of conditions is written once, before the
first call, and never changes.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
from statistics import mean
import uuid

from ..evaluation.asr_metrics import NORMALIZATION_VERSION
from ..evaluation.retrieval import sha256
from ..retrieval.dense import E5Embedder, model_ready
from ..retrieval.search import METHODS, build, error, load_jsonl
from ..runner.io import atomic_json
from ..runner.pilot import atomic_jsonl
from ..storage.paths import get_runs_dir, get_runtime_root
from .answers import PRICES, ask, commit_id, load_config, make_llm, skipped
from .budget import Budget
from .prompt import VERSION, prompt_hash

# A result stays, even a bad one. A call without a reply is tried again at the next start.
FINAL = {"success", "invalid_output", "skipped"}


def make_plan(questions, asr_run, split):
    """One line per answer. Returns (plan, questions left out) or raises ValueError."""
    inputs = {r["case_id"]: r for r in load_jsonl(asr_run / "inputs.jsonl")}
    spoken = {p["case_id"]: p for p in load_jsonl(asr_run / "predictions.jsonl")}
    if set(inputs) != set(spoken) or any(r["split"] != split for r in inputs.values()):
        raise ValueError("wrong_recordings")
    # A crash of the transcription program is not a recognition error: transcribe again first.
    if any(p["status"] != "success" for p in spoken.values()):
        raise ValueError("transcription_incomplete")
    takes = {}
    for case_id, row in inputs.items():
        takes.setdefault(row["group_id"], {})[row["speaker_id"]] = spoken[case_id]
    voices = {row["speaker_id"] for row in inputs.values()}
    selected = [q for q in questions if q["split"] == split]
    complete = [q for q in selected if set(takes.get(q["case_id"], {})) == voices]
    # The test questions are used once: only with every recording of both voices.
    if not complete or split == "test" and (len(complete) < len(selected) or len(voices) < 2):
        raise ValueError("recordings_incomplete")
    plan = []
    for question in complete:
        queries = [("exact_text", question["query_reference"], None)]
        for _, take in sorted(takes[question["case_id"]].items()):
            queries.append(("asr_transcript", (take["raw_output"] or "").strip() or None,
                            {"run_id": asr_run.name, "case_id": take["case_id"]}))
        for branch, query, source in queries:
            plan += [{"case_id": question["case_id"], "branch": branch, "retrieval_method": method,
                      "query": query, "asr_source": source} for method in METHODS]
    return plan, len(selected) - len(complete)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def source_hash():
    """The program itself: a commit id does not show changes that are not committed."""
    root = Path(__file__).resolve().parents[1]
    return digest([[p.relative_to(root).as_posix(), sha256(p)] for p in sorted(root.rglob("*.py"))])


def earlier_test_run():
    """The test questions are used once: a second start could pick the better result."""
    for path in get_runs_dir().glob("*/run.json"):
        try:
            config = json.loads(path.read_text(encoding="utf-8"))["config"]
            if config["split"] == "test" and "plan_hash" in config:
                return path.parent.name
        except (ValueError, KeyError, TypeError):
            continue  # another kind of run
    return None


def key_of(row):
    """The condition of a planned or a saved answer."""
    source = row["asr_source"]
    return row["case_id"], source["case_id"] if source else "typed", row["retrieval_method"]


def count_final(predictions):
    return sum(p["status"] in FINAL for p in predictions)


def run_experiment(config_path, questions_path, passages_path, split="dev", asr_run=None,
                   resume=None, llm=None, searches=None):
    config, questions = load_config(config_path), load_jsonl(questions_path)
    passages = {p["passage_id"]: p for p in load_jsonl(passages_path)}
    fixed = {"code_commit": commit_id(), "dataset_hash": sha256(Path(questions_path)),
             "kb_hash": sha256(Path(passages_path)), "config_hash": digest(config),
             "prompt_hash": prompt_hash()}
    run_id = str(uuid.UUID(resume)) if resume else str(uuid.uuid4())
    out = get_runs_dir() / run_id
    predictions = []
    if resume:
        run = json.loads((out / "run.json").read_text(encoding="utf-8"))
        plan = load_jsonl(out / "plan.jsonl")
        changed = [name for name, value in fixed.items() if run[name] != value]
        changed += [name for name, value in (("plan_hash", digest(plan)), ("source_hash", source_hash()))
                    if run["config"][name] != value]
        if changed:  # mixed settings would make the comparison meaningless
            return error("changed_since_start: " + ", ".join(changed))
        if (out / "predictions.jsonl").exists():
            predictions = [p for p in load_jsonl(out / "predictions.jsonl") if p["status"] in FINAL]
    else:
        earlier = earlier_test_run() if split == "test" else None
        if earlier:
            return error(f"test_already_started: {earlier}")
        try:
            plan, left_out = make_plan(questions, get_runs_dir() / str(uuid.UUID(asr_run)), split)
        except ValueError as problem:
            return error(str(problem))
        run = dict(
            schema_version="1.0", run_id=run_id, started_at=datetime.now(timezone.utc).isoformat(),
            **fixed, model_id=config["model"], model_revision=config["model"],
            normalization_version=NORMALIZATION_VERSION,
            environment={"python": platform.python_version(), "os": platform.system()},
            cost_status="external-estimated-eur" if any(PRICES[config["model"]]) else "external-free-plan",
            planned=len(plan),
            scope="FINAL test questions" if split == "test" else "DEV rehearsal; not the final experiment",
            config={**config, "prompt_version": VERSION, "split": split, "asr_run": asr_run,
                    "questions_left_out": left_out, "plan_hash": digest(plan), "source_hash": source_hash()})
    done = {key_of(p) for p in predictions}
    todo = [item for item in plan if key_of(item) not in done]
    stopped = None
    if todo:
        if searches is None:
            if not model_ready():
                return error("embedding_model_missing")
            embed = E5Embedder()
            searches = {m: build(m, list(passages.values()), embed) for m in METHODS}
        llm = llm or make_llm(config)
        if llm is None:
            return error("api_key_missing")  # see .env.example
        budget = Budget(get_runtime_root() / "spending.jsonl", config["budget_eur"])
        budget.spent()  # a damaged ledger must stop the run before it starts
        run.update(status="running", finished_at=None)
        out.mkdir(parents=True, exist_ok=True)
        if not resume:
            atomic_jsonl(out / "plan.jsonl", plan)
        atomic_json(out / "run.json", run)
        try:
            for item in todo:
                result, found, can_continue = answer(item, searches, passages, config, llm, budget)
                if not can_continue:  # not saved: the next start asks it again
                    stopped = result["error_code"]
                    break
                predictions.append({
                    "schema_version": "1.0", "run_id": run_id,
                    **{k: item[k] for k in ("case_id", "branch", "retrieval_method", "asr_source")},
                    "retrieved_passage_ids": [r["passage_id"] for r in found],
                    "retrieved_passages": [{"passage_id": r["passage_id"], "rank": i, "score": r["score"]}
                                           for i, r in enumerate(found, 1)], **result})
                atomic_jsonl(out / "predictions.jsonl", predictions)
        finally:
            run["status"] = "completed" if count_final(predictions) == len(plan) else "partial"
            run["finished_at"] = datetime.now(timezone.utc).isoformat()
            atomic_json(out / "run.json", run)
    complete = count_final(predictions) == len(plan)
    if complete and run["status"] != "completed":  # killed after the last answer
        run.update(status="completed", finished_at=datetime.now(timezone.utc).isoformat())
        atomic_json(out / "run.json", run)
    summary = {"run_id": run_id, "split": run["config"]["split"], "status": run["status"],
               "answered": count_final(predictions), "planned": len(plan),
               "questions_left_out": run["config"]["questions_left_out"], "stopped_by": stopped}
    if complete:
        summary["report"] = compare(predictions, questions)
        atomic_json(out / "report.json", summary["report"])
    else:
        summary["next"] = f"python -m quality_lab experiment --resume {run_id}"
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if complete else 2


def answer(item, searches, passages, config, llm, budget):
    if item["query"] is None:  # no transcript: a result of the spoken branch, not a pause
        return skipped("asr_failed"), [], True
    found = searches[item["retrieval_method"]].search(item["query"], config["passages_per_question"])
    result, can_continue = ask(item["query"], [passages[r["passage_id"]] for r in found], llm, budget)
    return result, found, can_continue


def compare(predictions, questions):
    """Typed against spoken, in percent. The unit is the question: its voices are averaged first."""
    known = {q["case_id"]: q for q in questions}
    checks = {
        "right_passage_given": lambda p, q: bool(set(q["gold_passage_ids"]) & set(p["retrieved_passage_ids"])),
        "expected_action": lambda p, q: (p["parsed_output"] or {}).get("action") == q["expected_action"],
    }
    report = {"note": "Automatic checks only. Whether an answer is correct needs human ratings.",
              "questions": len({p["case_id"] for p in predictions}), "methods": {}}
    for method in METHODS:
        report["methods"][method] = {}
        for name, check in checks.items():
            scores = {"exact_text": {}, "asr_transcript": {}}
            for p in predictions:
                question = known[p["case_id"]]
                if p["retrieval_method"] != method:
                    continue
                if name == "right_passage_given" and not question["gold_passage_ids"]:
                    continue  # the documents do not answer this question
                scores[p["branch"]].setdefault(p["case_id"], []).append(check(p, question))
            if not scores["exact_text"]:
                continue
            typed, spoken = (100 * mean(mean(s) for s in scores[branch].values())
                             for branch in ("exact_text", "asr_transcript"))
            report["methods"][method][name] = {
                "questions": len(scores["exact_text"]), "typed_percent": round(typed, 1),
                "spoken_percent": round(spoken, 1), "loss_points": round(typed - spoken, 1)}
    return report
