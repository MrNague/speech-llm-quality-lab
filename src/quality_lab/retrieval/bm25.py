"""BM25 keyword search over the passages."""
import math
import re
import unicodedata
from collections import Counter

K1 = 1.5  # how much repeating a word still helps
B = 0.75  # how much long passages are penalized


def tokenize(text):
    """Split a text into lowercase words without accents."""
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.findall(r"[a-z0-9]+", text)


class BM25:
    def __init__(self, passages):
        self.ids = [p["passage_id"] for p in passages]
        self.counts = [
            Counter(tokenize(f"{p['title']} {p.get('section', '')} {p['text']}"))
            for p in passages
        ]
        self.lengths = [sum(count.values()) for count in self.counts]
        self.average = sum(self.lengths) / len(passages) if passages else 0
        # In how many passages does each word appear?
        found_in = Counter(word for count in self.counts for word in count)
        self.idf = {
            word: math.log(1 + (len(passages) - n + 0.5) / (n + 0.5))
            for word, n in found_in.items()
        }

    def score(self, words, index):
        """Add up the value of each question word found in one passage."""
        count = self.counts[index]
        penalty = K1 * (1 - B + B * self.lengths[index] / self.average)
        return sum(
            self.idf[word] * count[word] * (K1 + 1) / (count[word] + penalty)
            for word in words
            if count[word]
        )

    def search(self, question, limit=5):
        """Return the best passages with their rank and score."""
        words = set(tokenize(question))
        scores = [(self.score(words, i), self.ids[i]) for i in range(len(self.ids))]
        found = sorted((s for s in scores if s[0] > 0), key=lambda s: (-s[0], s[1]))
        return [
            {"passage_id": passage_id, "rank": rank, "score": round(score, 4)}
            for rank, (score, passage_id) in enumerate(found[:limit], start=1)
        ]
