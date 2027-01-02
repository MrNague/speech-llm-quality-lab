import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import struct

import numpy as np
import pytest

ROOT = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location("prepare_lesmis", ROOT / "scripts/prepare_lesmis.py")
lesmis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lesmis)


def tone(hertz, rate, seconds=1):
    return 0.5 * np.sin(2 * np.pi * hertz * np.arange(rate * seconds) / rate)


def test_speech_sounds_are_kept_and_higher_ones_removed():
    for hertz in (100, 1000, 6000):
        copy = lesmis.resample(tone(hertz, 22050), 22050)
        assert len(copy) == 16000
        assert np.abs(copy - tone(hertz, 16000))[200:-200].max() < 0.001
    # 10 kHz does not exist at 16 kHz. Without the filter it would come back as a false 6 kHz sound.
    assert np.abs(lesmis.resample(tone(10000, 22050), 22050))[200:-200].max() < 0.001


def float_wav(samples, kind=3):
    data = np.asarray(samples, "<f4").tobytes()
    return (b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " +
            struct.pack("<IHHIIHH", 16, kind, 1, 22050, 88200, 4, 32) + b"data" + struct.pack("<I", len(data)) + data)


def test_damaged_or_unexpected_files_are_refused(tmp_path):
    path, good = tmp_path / "a.wav", float_wav([0.0, 0.5])
    path.write_bytes(good)
    samples, rate = lesmis.read_float_wav(path)
    assert samples.tolist() == [0, 0.5] and rate == 22050
    for content in (b"", good[:-1], good[:30], float_wav([0.0], kind=1), float_wav([float("nan")])):
        path.write_bytes(content)
        with pytest.raises(ValueError):
            lesmis.read_float_wav(path)


def test_a_failed_conversion_leaves_no_old_manifest(tmp_path):
    (tmp_path / "labels").mkdir()
    labels, output = tmp_path / "labels/labels.csv", tmp_path / "out"
    labels.write_text("audio_path;validated_text;review_status\na.wav;un deux;approved\n", encoding="utf-8")
    (tmp_path / "a.wav").write_bytes(float_wav(tone(300, 22050, 4)))
    assert lesmis.prepare(labels, output)["valid"]
    (tmp_path / "a.wav").write_bytes(float_wav(3 * tone(300, 22050, 4)))
    with pytest.raises(ValueError, match="Too loud"):
        lesmis.prepare(labels, output)
    assert not (output / "audio_manifest.jsonl").exists()


def test_the_corpus_is_valid_repeatable_and_the_originals_stay(tmp_path):
    def originals():
        return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT / "data/lesmis").glob("*.wav")}
    before = originals()
    result = lesmis.prepare(output=tmp_path)
    assert result == {"valid": True, "total": 20, "approved": 20, "errors": []}
    manifest = (tmp_path / "audio_manifest.jsonl").read_bytes()
    lesmis.prepare(output=tmp_path)
    assert (tmp_path / "audio_manifest.jsonl").read_bytes() == manifest and originals() == before

    with lesmis.LABELS.open(encoding="utf-8-sig", newline="") as file:
        labels = list(csv.DictReader(file, delimiter=";"))
    for row, label in zip(map(json.loads, manifest.decode().splitlines()), labels, strict=True):
        assert row["reference_text"] == label["validated_text"]
        assert abs(row["duration_s"] - float(label["duration_sec"].replace(",", "."))) < 0.02
