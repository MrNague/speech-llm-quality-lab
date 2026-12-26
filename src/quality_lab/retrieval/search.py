"""Search command: print the best passages for one question as JSON."""
import json
import sys

from .bm25 import BM25


def error(code):
    print(json.dumps({"valid": False, "errors": [{"code": code}]}))
    return 2


def run_search(question, path, limit):
    if not question.strip():
        return error("empty_question")
    if limit < 1:
        return error("invalid_limit")
    lines = path.read_text(encoding="utf-8").splitlines()
    passages = {p["passage_id"]: p for p in map(json.loads, filter(None, lines))}
    results = BM25(list(passages.values())).search(question, limit)
    for result in results:
        passage = passages[result["passage_id"]]
        result["title"] = passage["title"]
        result["source_url"] = passage.get("source_url")
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0
