"""Versioned corpus metrics. Rates are fractions; insertions can make WER > 1."""
import unicodedata

NORMALIZATION_VERSION = "fr-v2"


def normalize(text, mode="normalized"):
    if mode not in {"raw", "normalized"}:
        raise ValueError("Unknown text mode")
    if not isinstance(text, str):
        raise ValueError(f"Text must be a string, got {type(text).__name__}")
    text = unicodedata.normalize("NFC", text).strip()
    if mode == "raw":
        return text

    text = text.lower()
    result = []

    for index, char in enumerate(text):
        previous = text[index - 1] if index > 0 else ""
        following = text[index + 1] if index + 1 < len(text) else ""

        # Preserve punctuation between digits: decimals, times and ratios.
        numeric_separator = (
            char in ".,:/"
            and previous.isdecimal()
            and following.isdecimal()
        )

        # Preserve a minus before a number, including a spaced minus.
        numeric_minus = (
            char in "-−"
            and text[index + 1:].lstrip()[:1].isdecimal()
        )

        if numeric_separator or numeric_minus:
            result.append(char)
        elif char in "'’ʼ＇" or unicodedata.category(char) == "Pd":
            result.append(" ")
        elif not unicodedata.category(char).startswith("P"):
            result.append(char)

    return " ".join("".join(result).split())



def edits(reference, hypothesis):
    # Deterministic tie order: match/substitution, deletion, insertion.
    previous = [(j, 0, 0, j) for j in range(len(hypothesis)+1)]
    for i, r in enumerate(reference, 1):
        current = [(i, 0, i, 0)]
        for j, h in enumerate(hypothesis, 1):
            cost, s, d, ins = previous[j-1]
            sub = (cost+(r != h), s+(r != h), d, ins)
            cost, s, d, ins = previous[j]
            delete = (cost+1, s, d+1, ins)
            cost, s, d, ins = current[j-1]
            insert = (cost+1, s, d, ins+1)
            current.append(min((sub, delete, insert), key=lambda x: x[0]))
        previous = current
    _, s, d, i = previous[-1]
    return {"substitutions": s, "deletions": d, "insertions": i,
            "errors": s+d+i, "reference_units": len(reference)}


def align(reference, hypothesis):
    """Return [said, heard] for each word, with None for a missing side. Same choices as `edits`."""
    rows = [list(range(len(hypothesis)+1))]
    for i, r in enumerate(reference, 1):
        row = [i]
        for j, h in enumerate(hypothesis, 1):
            row.append(min(rows[-1][j-1]+(r != h), rows[-1][j]+1, row[-1]+1))
        rows.append(row)
    pairs, i, j = [], len(reference), len(hypothesis)
    while i or j:
        if i and j and rows[i][j] == rows[i-1][j-1]+(reference[i-1] != hypothesis[j-1]):
            i, j = i-1, j-1
            pairs.append([reference[i], hypothesis[j]])
        elif i and rows[i][j] == rows[i-1][j]+1:
            i -= 1
            pairs.append([reference[i], None])
        else:
            j -= 1
            pairs.append([None, hypothesis[j]])
    return pairs[::-1]


def corpus_metrics(pairs, mode="normalized"):
    words = dict(substitutions=0, deletions=0, insertions=0, errors=0, reference_units=0)
    chars = words.copy()
    count = 0
    for reference, hypothesis in pairs:
        ref, hyp = normalize(reference, mode), normalize(hypothesis, mode)
        if not ref:
            raise ValueError("Empty reference after normalization")
        w = edits(ref.split(), hyp.split())
        c = edits(ref if mode == "raw" else ref.replace(" ", ""),
                  hyp if mode == "raw" else hyp.replace(" ", ""))
        for key in words:
            words[key] += w[key]; chars[key] += c[key]
        count += 1
    return {"normalization_version": NORMALIZATION_VERSION, "mode": mode, "cases": count,
            "wer": words["errors"]/words["reference_units"] if words["reference_units"] else None,
            "cer": chars["errors"]/chars["reference_units"] if chars["reference_units"] else None,
            "words": words, "characters": chars}
