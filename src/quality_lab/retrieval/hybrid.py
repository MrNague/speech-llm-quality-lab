"""Hybrid search: merge several rankings with Reciprocal Rank Fusion (RRF)."""

RRF_K = 60  # usual value; a larger one reduces the advantage of the first ranks
DEPTH = 50  # how many results of each method take part in the fusion


class Hybrid:
    def __init__(self, *methods):
        self.methods = methods

    def search(self, question, limit=5):
        """Add 1 / (RRF_K + rank) for each method. Raw scores are never compared."""
        scores = {}
        for method in self.methods:
            for result in method.search(question, max(limit, DEPTH)):
                passage_id = result["passage_id"]
                scores[passage_id] = scores.get(passage_id, 0) + 1 / (RRF_K + result["rank"])
        found = sorted(scores.items(), key=lambda s: (-s[1], s[0]))
        return [
            {"passage_id": passage_id, "rank": rank, "score": round(score, 6)}
            for rank, (passage_id, score) in enumerate(found[:limit], start=1)
        ]
