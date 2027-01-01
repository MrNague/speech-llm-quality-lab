"""Answer the questions with an LLM, from the passages that the search finds."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import subprocess
from time import perf_counter
import uuid

from ..evaluation.asr_metrics import NORMALIZATION_VERSION
from ..evaluation.retrieval import sha256
from ..retrieval.dense import model_ready
from ..retrieval.search import build, error, load_jsonl
from ..runner.io import atomic_json
from ..runner.pilot import atomic_jsonl
from ..storage.paths import get_runs_dir, get_runtime_root
from .budget import OVERHEAD_TOKENS, Budget, BudgetExceeded, cost_eur, highest_cost
from . import claude, groq
from .llm import LLMError, read_key
from .prompt import SCHEMA, SYSTEM, VERSION, parse, prompt_hash, user_prompt


PRICES = {**groq.PRICES, **claude.PRICES}


def ask(question, passages, llm, budget):
    """One call. Returns the prediction fields, and whether later calls can work."""
    user = user_prompt(question, passages)
    highest = highest_cost(llm, SYSTEM, user, json.dumps(SCHEMA))
    try:
        entry = budget.reserve(highest)
    except BudgetExceeded:
        return skipped("budget_exceeded"), False
    start = perf_counter()
    try:
        reply = llm.complete(SYSTEM, user, SCHEMA)
    except LLMError as problem:
        elapsed = max(0.0, perf_counter() - start - problem.waited_s)
        if not problem.billed:
            budget.settle(entry, 0)
        # Without a reply the tokens are unknown: the highest cost is kept.
        usage = {"input_tokens": None, "output_tokens": None,
                 "cost_eur": highest if problem.billed else 0}
        return dict(status=problem.status, raw_output=None, parsed_output=None,
                    elapsed_s=elapsed, error_code=problem.code, usage=usage), not problem.fatal
    elapsed = max(0.0, perf_counter() - start - reply.waited_s)
    cost = cost_eur(llm.usd_per_mtok, reply.input_tokens, reply.output_tokens)
    budget.settle(entry, cost)
    parsed, code = (None, reply.problem) if reply.problem else parse(reply.text, passages)
    return dict(status="invalid_output" if code else "success", raw_output=reply.text,
                parsed_output=parsed, elapsed_s=elapsed, error_code=code,
                usage={"input_tokens": reply.input_tokens, "output_tokens": reply.output_tokens,
                       "cost_eur": cost}), True


def skipped(code):
    return dict(status="skipped", raw_output=None, parsed_output=None, elapsed_s=0,
                error_code=code, usage={"input_tokens": 0, "output_tokens": 0, "cost_eur": 0})


def load_config(path):
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    if (config.get("schema_version") != "1.0" or config.get("external_enabled") is not True
            or config["model"] not in PRICES or not 0 <= config["budget_eur"] <= 5
            or not 0 < config["timeout_s"] <= 600 or config["passages_per_question"] < 1
            or not 0 < config["max_tokens"] <= 16000):
        raise ValueError("Invalid answer configuration")
    return config


def make_llm(config):
    """The model of the configuration, or None without a key."""
    provider, model_class = ((groq, groq.Groq) if config["model"] in groq.PRICES
                             else (claude, claude.Claude))
    key = read_key(provider.KEY)
    return model_class(config["model"], config["effort"], config["max_tokens"],
                       config["timeout_s"], key) if key else None


def commit_id():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True,
                                       stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def run_answers(config_path, questions_path, passages_path, method="hybrid", limit=None,
                estimate=False, llm=None, search=None):
    config = load_config(config_path)
    if limit is not None and limit < 1:
        return error("invalid_limit")
    # Only dev: the test questions stay closed until the final experiment (T11).
    questions = [q for q in load_jsonl(questions_path) if q["split"] == "dev"][:limit]
    passages = {p["passage_id"]: p for p in load_jsonl(passages_path)}
    if not questions:
        return error("no_question")
    if search is None:
        if method != "bm25" and not model_ready():
            return error("embedding_model_missing")
        search = build(method, list(passages.values()))
    budget = Budget(get_runtime_root() / "spending.jsonl", config["budget_eur"])
    if estimate:
        return print_estimate(config, questions, passages, search, budget)
    if llm is None:
        llm = make_llm(config)
        if llm is None:
            return error("api_key_missing")  # see .env.example
    budget.spent()  # a damaged ledger must stop the run before it starts
    run_id = str(uuid.uuid4())
    out = get_runs_dir() / run_id
    run = dict(
        schema_version="1.0", run_id=run_id, status="running",
        started_at=datetime.now(timezone.utc).isoformat(), finished_at=None,
        code_commit=commit_id(), dataset_hash=sha256(Path(questions_path)),
        kb_hash=sha256(Path(passages_path)),
        config_hash=hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest(),
        model_id=llm.model, model_revision=llm.model, prompt_hash=prompt_hash(),
        normalization_version=NORMALIZATION_VERSION,
        environment={"python": platform.python_version(), "os": platform.system()},
        cost_status="external-estimated-eur" if any(llm.usd_per_mtok) else "external-free-plan", planned=len(questions),
        scope="DEV answers; not the final experiment",
        config={**config, "retrieval_method": method, "prompt_version": VERSION})
    atomic_json(out / "run.json", run)
    predictions, stopped = [], None
    try:
        for question in questions:
            found = search.search(question["query_reference"], config["passages_per_question"])
            if stopped:
                result = skipped(stopped)
            else:
                result, can_continue = ask(question["query_reference"],
                                           [passages[r["passage_id"]] for r in found], llm, budget)
                if not can_continue:
                    stopped = result["error_code"]
            predictions.append(dict(
                schema_version="1.0", run_id=run_id, case_id=question["case_id"],
                branch="exact_text", retrieval_method=method,
                retrieved_passage_ids=[r["passage_id"] for r in found],
                retrieved_passages=[{"passage_id": r["passage_id"], "rank": i, "score": r["score"]}
                                    for i, r in enumerate(found, 1)], **result))
            atomic_jsonl(out / "predictions.jsonl", predictions)
        good = sum(p["status"] == "success" for p in predictions)
        run["status"] = "completed" if good == len(predictions) else "partial" if good else "failed"
    except BaseException:
        run["status"] = "failed"
        raise
    finally:
        run["finished_at"] = datetime.now(timezone.utc).isoformat()
        atomic_json(out / "run.json", run)
    print(json.dumps({
        "run_id": run_id, "status": run["status"], "answered": good, "planned": len(questions),
        "errors": sorted({p["error_code"] for p in predictions if p["error_code"]}),
        "run_cost_eur": round(sum(p["usage"]["cost_eur"] for p in predictions), 4),
        "total_spent_eur": round(budget.spent(), 4), "budget_eur": config["budget_eur"],
    }, indent=2))
    return 0 if run["status"] == "completed" else 2


def print_estimate(config, questions, passages, search, budget):
    """Cost before paying: free, no key and no call to the provider."""
    sizes = []
    for question in questions:
        found = search.search(question["query_reference"], config["passages_per_question"])
        user = user_prompt(question["query_reference"], [passages[r["passage_id"]] for r in found])
        sizes.append(len((SYSTEM + user + json.dumps(SCHEMA)).encode("utf-8")))
    highest = {model: round(sum(cost_eur(price, size + OVERHEAD_TOKENS, config["max_tokens"])
                                for size in sizes), 4) for model, price in PRICES.items()}
    print(json.dumps({"questions": len(questions), "highest_cost_eur": highest,
                      "mean_prompt_bytes": round(sum(sizes) / len(sizes)),
                      "total_spent_eur": round(budget.spent(), 4),
                      "budget_eur": config["budget_eur"]}, indent=2))
    return 0
