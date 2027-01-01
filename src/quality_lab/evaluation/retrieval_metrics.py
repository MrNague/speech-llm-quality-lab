"""Retrieval metrics for one question. Passages are given as IDs, best first."""


def recall_at_k(found, gold, k=5):
    """Share of the gold passages that appear in the first k results."""
    if not gold:
        raise ValueError("A question without gold passages cannot be scored")
    return len(set(found[:k]) & set(gold)) / len(set(gold))


def hit_at_k(found, gold, k=5):
    """1 if at least one gold passage appears in the first k results, else 0."""
    return int(recall_at_k(found, gold, k) > 0)


def reciprocal_rank(found, gold):
    """1 / rank of the first gold passage, or 0 if none was found."""
    if not gold:
        raise ValueError("A question without gold passages cannot be scored")
    for rank, passage_id in enumerate(found, start=1):
        if passage_id in gold:
            return 1 / rank
    return 0.0
