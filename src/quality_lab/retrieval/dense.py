"""Dense search: compare the meaning of texts through vectors."""
import hashlib
import json
import os
from pathlib import Path

MODEL_PATH = Path("models/multilingual-e5-small")
CACHE = Path("artifacts/embeddings")
MAX_TOKENS = 512  # limit of the model
BATCH = 8


def model_ready(path=MODEL_PATH):
    """The download script writes this file last, once the model is complete."""
    return (Path(path) / "quality_lab_model.json").is_file()


class E5Embedder:
    """Run multilingual-e5-small locally on the CPU. Nothing is sent or downloaded."""

    def __init__(self, path=MODEL_PATH):
        import onnxruntime
        from tokenizers import Tokenizer

        path = Path(path)
        identity = (path / "quality_lab_model.json").read_text(encoding="utf-8")
        self.revision = json.loads(identity)["model_revision"]
        self.tokenizer = Tokenizer.from_file(str(path / "onnx/tokenizer.json"))
        self.tokenizer.enable_truncation(MAX_TOKENS)
        self.tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
        self.session = onnxruntime.InferenceSession(
            str(path / "onnx/model.onnx"), providers=["CPUExecutionProvider"]
        )
        self.inputs = {item.name for item in self.session.get_inputs()}

    def __call__(self, texts):
        """Return one vector of length 1 per text."""
        import numpy as np

        # Texts of similar length go together, to avoid computing on padding.
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
        vectors = [None] * len(texts)
        for start in range(0, len(texts), BATCH):
            indexes = order[start:start + BATCH]
            encoded = self.tokenizer.encode_batch([texts[i] for i in indexes])
            ids = np.array([e.ids for e in encoded], dtype=np.int64)
            mask = np.array([e.attention_mask for e in encoded], dtype=np.int64)
            feed = {
                "input_ids": ids,
                "attention_mask": mask,
                "token_type_ids": np.zeros_like(ids),
            }
            feed = {name: value for name, value in feed.items() if name in self.inputs}
            hidden = self.session.run(None, feed)[0]
            weights = mask[:, :, None]
            means = (hidden * weights).sum(axis=1) / weights.sum(axis=1)
            means /= np.linalg.norm(means, axis=1, keepdims=True)
            for index, vector in zip(indexes, means):
                vectors[index] = vector
        return np.array(vectors, dtype=np.float32)


def passage_text(passage):
    """E5 expects the prefix 'passage: ' for documents and 'query: ' for questions."""
    return f"passage: {passage['title']} {passage.get('section', '')} {passage['text']}"


class Dense:
    def __init__(self, passages, embed, cache=None):
        """Use `cache` to keep the passage vectors in a folder between two runs."""
        self.ids = [p["passage_id"] for p in passages]
        self.embed = embed
        self.vectors = self._load([passage_text(p) for p in passages], cache)

    def _load(self, texts, cache):
        import numpy as np

        if not texts:
            return None
        if cache is None:
            return self.embed(texts)
        # Another text or another model revision gives another file.
        content = json.dumps([self.embed.revision, MAX_TOKENS, texts])
        path = Path(cache) / f"{hashlib.sha256(content.encode()).hexdigest()}.npy"
        if path.exists():
            return np.load(path, allow_pickle=False)
        vectors = self.embed(texts)
        path.parent.mkdir(parents=True, exist_ok=True)
        # Renamed only once complete, so an interrupted run leaves no broken cache.
        partial = path.with_name(f"{path.stem}.{os.getpid()}.partial.npy")
        np.save(partial, vectors, allow_pickle=False)
        os.replace(partial, path)
        return vectors

    def search(self, question, limit=5):
        """Return the closest passages with their rank and cosine similarity."""
        if not self.ids or not question.strip():
            return []
        scores = self.vectors @ self.embed([f"query: {question}"])[0]
        found = sorted(zip(scores.tolist(), self.ids), key=lambda s: (-s[0], s[1]))
        return [
            {"passage_id": passage_id, "rank": rank, "score": round(score, 4)}
            for rank, (score, passage_id) in enumerate(found[:limit], start=1)
        ]
