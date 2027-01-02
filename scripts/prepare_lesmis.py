"""Make the Les Misérables recordings usable: 16 kHz PCM16 copies and their manifest.

The originals in data/lesmis are only read. Everything is written to data/local/lesmis, which Git ignores.
Run it again at any time: the same originals and labels give the same result.
"""
import csv
import hashlib
import json
from pathlib import Path
import struct
import sys
import wave

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quality_lab.data.validation import validate_manifest  # noqa: E402

LABELS = ROOT / "data/labels/lesmis_validation.csv"
OUTPUT = ROOT / "data/local/lesmis"
SOURCE = "Les Misérables, tome 5, LibriVox; probably from CSS10 French (docs/datasets/lesmis_validation.md)"
RATE = 16000


def read_float_wav(path):
    """Return (samples, rate) of a mono 32-bit float WAV. The standard `wave` module cannot read this format."""
    content = Path(path).read_bytes()
    if content[:4] != b"RIFF" or content[8:12] != b"WAVE":
        raise ValueError(f"Not a WAV file: {path}")
    chunks, at = {}, 12
    while at + 8 <= len(content):
        name, size = struct.unpack("<4sI", content[at:at + 8])
        chunks.setdefault(name, content[at + 8:at + 8 + size])
        if len(chunks[name]) < size and name == b"data":
            raise ValueError(f"Truncated file: {path}")
        at += 8 + size + size % 2
    if b"fmt " not in chunks or b"data" not in chunks:
        raise ValueError(f"Incomplete WAV file: {path}")
    kind, channels, rate, _, _, bits = struct.unpack("<HHIIHH", chunks[b"fmt "][:16])
    if (kind, channels, bits) != (3, 1, 32):
        raise ValueError(f"Expected mono 32-bit float: {path}")
    samples = np.frombuffer(chunks[b"data"], "<f4").astype(np.float64)
    if not np.isfinite(samples).all():
        raise ValueError(f"Invalid samples: {path}")
    return samples, rate


def resample(samples, rate, target=RATE, half_width=48):
    """Change the sample rate with a low-pass filter, so that high sounds do not fold into the speech."""
    divisor = np.gcd(rate, target)
    up, down = target // divisor, rate // divisor
    count = len(samples) * up // down
    places = np.arange(count) * down
    first, phase = places // up, places % up
    offsets = np.arange(-half_width + 1, half_width + 1)
    distance = offsets[None, :] - (np.arange(up) / up)[:, None]
    cutoff = 0.95 * min(1, target / rate)
    filters = cutoff * np.sinc(cutoff * distance) * np.cos(np.pi * distance / (2 * half_width)) ** 2
    filters /= filters.sum(axis=1, keepdims=True)
    padded = np.pad(samples, half_width)
    result = np.empty(count)
    for start in range(0, count, RATE):  # one second at a time, to keep the memory small
        part = slice(start, start + RATE)
        result[part] = (padded[first[part, None] + half_width + offsets] * filters[phase[part]]).sum(axis=1)
    return result


def prepare(labels=LABELS, output=OUTPUT):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    manifest = output / "audio_manifest.jsonl"
    manifest.unlink(missing_ok=True)  # after an interruption, no old manifest describes the new files
    rows = []
    with Path(labels).open(encoding="utf-8-sig", newline="") as file:
        for label in csv.DictReader(file, delimiter=";"):
            original = Path(labels).parents[1] / label["audio_path"]
            samples = resample(*read_float_wav(original))
            if np.abs(samples).max() > 1:
                raise ValueError(f"Too loud, the copy would be distorted: {original}")
            copy = output / original.name
            with wave.open(str(copy), "wb") as stream:
                stream.setparams((1, 2, RATE, 0, "NONE", ""))
                stream.writeframes(np.round(samples * 32767).astype("<i2").tobytes())
            rows.append({
                "schema_version": "1.0", "case_id": original.stem, "group_id": "lesmis", "speaker_id": "lesmis-reader",
                "audio_path": copy.name, "audio_sha256": hashlib.sha256(copy.read_bytes()).hexdigest(),
                "duration_s": len(samples) / RATE, "sample_rate_hz": RATE, "reference_text": label["validated_text"],
                "primary_category": "literary", "tags": [], "split": "dev",
                "review_status": label["review_status"] or "pending", "source": SOURCE, "publication_allowed": False})
    draft = manifest.with_suffix(".tmp")
    draft.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8", newline="\n")
    draft.replace(manifest)
    return validate_manifest(output)


if __name__ == "__main__":
    result = prepare()
    print(json.dumps(result, indent=2))
    raise SystemExit(not result["valid"])
