"""Search command: print the best passages for one question as JSON."""
import json
import sys

from .bm25 import BM25
from .dense import CACHE, Dense, E5Embedder, model_ready
from .hybrid import Hybrid

METHODS = ("bm25", "dense", "hybrid")


def error(code):
    print(json.dumps({"valid": False, "errors": [{"code": code}]}))
    return 2


def load_jsonl(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def build(method, passages, embed=None):
    """Prepare one search method. Dense and hybrid need the local model."""
    if method == "bm25":
        return BM25(passages)
    dense = Dense(passages, embed or E5Embedder(), cache=CACHE)
    return dense if method == "dense" else Hybrid(BM25(passages), dense)


def run_search(question, path, limit, method="bm25"):
    if not question.strip():
        return error("empty_question")
    if limit < 1:
        return error("invalid_limit")
    if method != "bm25" and not model_ready():
        return error("embedding_model_missing")  # scripts/download_embedding_model.py
    passages = {p["passage_id"]: p for p in load_jsonl(path)}
    results = build(method, list(passages.values())).search(question, limit)
    for result in results:
        passage = passages[result["passage_id"]]
        result["title"] = passage["title"]
        result["source_url"] = passage.get("source_url")
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0
