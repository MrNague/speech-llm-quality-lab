"""Download the embedding model used by dense search. Explicit action, about 490 MB."""
import json
from pathlib import Path

from huggingface_hub import snapshot_download

MODEL = "intfloat/multilingual-e5-small"
REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"  # MIT license, checked on 2027-01-01
TARGET = Path(__file__).resolve().parents[1] / "models" / "multilingual-e5-small"


def main():
    identity = TARGET / "quality_lab_model.json"
    if identity.exists():
        raise SystemExit("The model is already there. Nothing was changed.")
    snapshot_download(
        repo_id=MODEL,
        revision=REVISION,
        local_dir=TARGET,
        allow_patterns=["onnx/model.onnx", "onnx/tokenizer.json"],
    )
    # Written last: its presence means that the download is complete.
    record = {"model_id": MODEL, "model_revision": REVISION, "license": "mit"}
    identity.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(f"Model saved in {TARGET}")


if __name__ == "__main__":
    main()
