import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from quality_lab.retrieval.bm25 import BM25, tokenize

ROOT = Path(__file__).parents[1]
PASSAGES = [
    {"passage_id": "F1-001", "title": "Logement", "text": "Le préavis est de trois mois."},
    {"passage_id": "F2-001", "title": "Logement", "text": "Le bail peut interdire les animaux."},
    {"passage_id": "F3-001", "title": "Travail", "text": "Le contrat dure six mois."},
]


def run_cli(*args):
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    result = subprocess.run(
        [sys.executable, "-m", "quality_lab", "search", *args],
        cwd=ROOT, env=env, capture_output=True, encoding="utf-8", timeout=30,
    )
    return result.returncode, json.loads(result.stdout)


def test_tokenize_ignores_case_and_accents():
    assert tokenize("L'EMPLOYÉ a 6 mois") == ["l", "employe", "a", "6", "mois"]


def test_best_passage_comes_first():
    results = BM25(PASSAGES).search("préavis de trois mois")
    assert results[0]["passage_id"] == "F1-001"
    assert [r["rank"] for r in results] == list(range(1, len(results) + 1))
    scores = [r["score"] for r in results]
    assert scores == sorted(scores, reverse=True)


def test_rare_word_is_worth_more_than_common_word():
    idf = BM25(PASSAGES).idf
    assert idf["animaux"] > idf["le"]


def test_limit_and_equal_scores_are_stable():
    same = [{"passage_id": i, "title": "", "text": "bail"} for i in ("B", "A", "C")]
    assert [r["passage_id"] for r in BM25(same).search("bail", 2)] == ["A", "B"]


@pytest.mark.parametrize("question", ["", "   ", "?!", "xyzqw"])
def test_empty_question_or_no_match_returns_nothing(question):
    assert BM25(PASSAGES).search(question) == []


def test_no_passages():
    assert BM25([]).search("bail") == []


def test_cli_finds_the_right_guide():
    code, results = run_cli("Le propriétaire peut-il interdire les animaux ?", "--limit", "3")
    assert code == 0
    assert len(results) == 3
    assert results[0]["passage_id"].startswith("F2693-")
    assert results[0]["source_url"].endswith("/F2693")


def test_cli_no_match_is_not_an_error():
    assert run_cli("xyzqw") == (0, [])


@pytest.mark.parametrize("args, error", [
    (["  "], "empty_question"),
    (["bail", "--limit", "0"], "invalid_limit"),
    (["bail", "--passages", "missing.jsonl"], "configuration_or_io_error"),
])
def test_cli_errors(args, error):
    code, output = run_cli(*args)
    assert code == 2
    assert output["errors"] == [{"code": error}]
