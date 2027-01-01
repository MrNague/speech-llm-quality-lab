import json

import numpy as np
import pytest

from quality_lab.evaluation import retrieval as evaluation
from quality_lab.evaluation.retrieval_metrics import hit_at_k, recall_at_k, reciprocal_rank
from quality_lab.retrieval import search
from quality_lab.retrieval.dense import Dense
from quality_lab.retrieval.hybrid import Hybrid

PASSAGES = [
    {"passage_id": "A", "title": "Prix", "text": "timbre fiscal"},
    {"passage_id": "B", "title": "Logement", "text": "préavis"},
    {"passage_id": "C", "title": "Travail", "text": "contrat"},
]


class FakeEmbedder:
    """Two dimensions, chosen by hand: money and housing."""

    revision = "fake"

    def __init__(self):
        self.calls = []

    def __call__(self, texts):
        self.calls.append(list(texts))
        money = ("timbre", "coûte")
        housing = ("préavis", "logement")
        rows = [
            [any(w in t.lower() for w in money), any(w in t.lower() for w in housing)]
            for t in texts
        ]
        return np.array(rows, dtype=np.float32)


class Fixed:
    """A search method that always returns the same ranking."""

    def __init__(self, *ids):
        self.ids = ids

    def search(self, question, limit=5):
        return [{"passage_id": p, "rank": i, "score": 0} for i, p in enumerate(self.ids, 1)][:limit]


# Calculated by hand.
@pytest.mark.parametrize("found, gold, recall, hit, rank", [
    (["A", "B", "C"], ["A"], 1.0, 1, 1.0),
    (["A", "B", "C"], ["C", "Z"], 0.5, 1, 1 / 3),
    (["A", "B", "C", "D", "E", "F"], ["F"], 0.0, 0, 1 / 6),
    (["A"], ["Z"], 0.0, 0, 0.0),
    ([], ["Z"], 0.0, 0, 0.0),
])
def test_metrics_match_hand_calculation(found, gold, recall, hit, rank):
    assert recall_at_k(found, gold) == recall
    assert hit_at_k(found, gold) == hit
    assert reciprocal_rank(found, gold) == pytest.approx(rank)


def test_question_without_gold_passage_cannot_be_scored():
    with pytest.raises(ValueError):
        recall_at_k(["A"], [])
    with pytest.raises(ValueError):
        reciprocal_rank(["A"], [])


def test_dense_finds_a_passage_without_common_words():
    embed = FakeEmbedder()
    results = Dense(PASSAGES, embed).search("Combien ça coûte ?", 2)
    assert results[0] == {"passage_id": "A", "rank": 1, "score": 1.0}
    assert [r["passage_id"] for r in results] == ["A", "B"]  # equal scores: sorted by ID
    assert embed.calls[0][0] == "passage: Prix  timbre fiscal"
    assert embed.calls[1] == ["query: Combien ça coûte ?"]


def test_dense_with_nothing_to_search():
    assert Dense([], FakeEmbedder()).search("prix") == []
    assert Dense(PASSAGES, FakeEmbedder()).search("  ") == []


def test_dense_cache_is_reused_until_a_passage_changes(tmp_path):
    Dense(PASSAGES, FakeEmbedder(), cache=tmp_path)
    again = FakeEmbedder()
    assert Dense(PASSAGES, again, cache=tmp_path).search("coûte", 1)[0]["passage_id"] == "A"
    assert len(again.calls) == 1  # only the question
    changed = FakeEmbedder()
    Dense([{**PASSAGES[0], "text": "gratuit"}, *PASSAGES[1:]], changed, cache=tmp_path)
    assert len(changed.calls[0]) == 3
    assert not list(tmp_path.glob("*.partial.npy"))


def test_rrf_matches_hand_calculation():
    # A: 1/61 + 1/63, B: 1/62 + 1/61, C: 1/62, D: 1/63
    results = Hybrid(Fixed("A", "B", "D"), Fixed("B", "C", "A")).search("question")
    assert [r["passage_id"] for r in results] == ["B", "A", "C", "D"]
    assert results[0]["score"] == round(1 / 62 + 1 / 61, 6)
    assert results[1]["score"] == round(1 / 61 + 1 / 63, 6)


def test_rrf_respects_the_limit_and_sorts_ties_by_id():
    results = Hybrid(Fixed("B"), Fixed("A")).search("question", 1)
    assert [r["passage_id"] for r in results] == ["A"]


def write(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return path


def test_evaluation_keeps_the_splits_apart(tmp_path, capsys):
    def question(case_id, split, gold):
        return {"case_id": case_id, "split": split, "query_reference": "préavis", "gold_passage_ids": gold}

    questions = write(tmp_path / "q.jsonl", [
        question("Q1", "dev", ["B"]), question("Q2", "dev", ["A"]),
        question("Q3", "dev", []), question("Q4", "test", ["B"]),
    ])
    passages = write(tmp_path / "p.jsonl", PASSAGES)
    output = tmp_path / "out" / "report.json"
    evaluation.run_evaluation(questions, passages, methods=["bm25"], output=output)
    report = json.loads(capsys.readouterr().out)
    assert report == json.loads(output.read_text(encoding="utf-8"))
    assert (report["question_count"], report["excluded_without_gold"]) == (2, 1)
    bm25 = report["methods"]["bm25"]
    assert [q["case_id"] for q in bm25["questions"]] == ["Q1", "Q2"]
    assert (bm25["recall_at_5"], bm25["hits_at_5"], bm25["mrr"]) == (0.5, 1, 0.5)


def test_gold_passage_missing_from_the_corpus_is_an_error(tmp_path, capsys):
    questions = write(tmp_path / "q.jsonl", [
        {"case_id": "Q1", "split": "dev", "query_reference": "prix", "gold_passage_ids": ["Z"]},
    ])
    passages = write(tmp_path / "p.jsonl", PASSAGES)
    assert evaluation.run_evaluation(questions, passages, methods=["bm25"]) == 2
    assert "unknown_gold_passage" in capsys.readouterr().out


def test_missing_model_gives_a_clear_error(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(search, "model_ready", lambda: False)
    passages = write(tmp_path / "p.jsonl", PASSAGES)
    assert search.run_search("prix", passages, 5, "hybrid") == 2
    assert "embedding_model_missing" in capsys.readouterr().out


def test_evaluation_without_usable_question_is_an_error(tmp_path):
    questions = write(tmp_path / "q.jsonl", [])
    passages = write(tmp_path / "p.jsonl", PASSAGES)
    with pytest.raises(ValueError):
        evaluation.run_evaluation(questions, passages, methods=["bm25"])
