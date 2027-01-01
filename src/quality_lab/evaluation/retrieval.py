"""Compare the search methods on the same questions and the same passages."""
import hashlib
import json
import platform
import sys
from statistics import mean, median
from time import perf_counter

from ..retrieval.dense import E5Embedder, model_ready
from ..retrieval.search import METHODS, build, error, load_jsonl
from .retrieval_metrics import hit_at_k, recall_at_k, reciprocal_rank

K = 5
DEPTH = 50  # a gold passage found after this rank counts as not found


def evaluate(search, questions):
    """Score one method. Questions without gold passages must be removed before."""
    search.search(questions[0]["query_reference"], DEPTH)  # the first call is slower
    details, times = [], []
    for question in questions:
        start = perf_counter()
        results = search.search(question["query_reference"], DEPTH)
        times.append(perf_counter() - start)
        found = [r["passage_id"] for r in results]
        gold = question["gold_passage_ids"]
        details.append({
            "case_id": question["case_id"],
            "first_gold_rank": next((i for i, p in enumerate(found, 1) if p in gold), None),
            f"recall_at_{K}": recall_at_k(found, gold, K),
            f"hit_at_{K}": hit_at_k(found, gold, K),
            "reciprocal_rank": reciprocal_rank(found, gold),
        })
    return {
        f"recall_at_{K}": round(mean(d[f"recall_at_{K}"] for d in details), 4),
        f"hits_at_{K}": sum(d[f"hit_at_{K}"] for d in details),
        "mrr": round(mean(d["reciprocal_rank"] for d in details), 4),
        "median_ms": round(median(times) * 1000, 1),
        "questions": details,
    }


def sha256(path):
    # Git may change line endings on Windows: the hash must not depend on them.
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def memory_mb():
    try:
        import psutil
    except ImportError:
        return None
    return round(psutil.Process().memory_info().rss / 1e6)


def run_evaluation(questions_path, passages_path, split="dev", methods=METHODS, output=None):
    passages = load_jsonl(passages_path)
    selected = [q for q in load_jsonl(questions_path) if q["split"] == split]
    scored = [q for q in selected if q["gold_passage_ids"]]
    if not scored:
        raise ValueError("No question with gold passages in this split")
    known = {p["passage_id"] for p in passages}
    if any(not known.issuperset(q["gold_passage_ids"]) for q in scored):
        return error("unknown_gold_passage")  # the questions belong to other passages
    embed, loading = None, None
    if set(methods) - {"bm25"}:
        if not model_ready():
            return error("embedding_model_missing")
        start = perf_counter()
        embed = E5Embedder()
        loading = round(perf_counter() - start, 1)
    report = {
        "split": split,
        "question_count": len(scored),
        "excluded_without_gold": len(selected) - len(scored),
        "passage_count": len(passages),
        "questions_sha256": sha256(questions_path),
        "passages_sha256": sha256(passages_path),
        "embedding_revision": embed.revision if embed else None,
        "model_load_s": loading,
        "processor": platform.processor(),
        "methods": {},
    }
    for method in methods:
        start = perf_counter()
        search = build(method, passages, embed)
        seconds = round(perf_counter() - start, 1)
        report["methods"][method] = {"index_s": seconds, **evaluate(search, scored)}
    report["process_memory_mb"] = memory_mb()
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text + "\n", encoding="utf-8", newline="\n")
    sys.stdout.reconfigure(encoding="utf-8")
    print(text)
    return 0
