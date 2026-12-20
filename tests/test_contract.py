import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).parents[1]
SCHEMAS = ROOT / "src/quality_lab/data/schemas"
SAMPLES = ROOT / "data/samples"

FILES = {
    "runs": "run",
    "llm_cases": "llm_cases",
    "knowledge": "knowledge",
    "predictions": "predictions",
    "ratings": "ratings",
    "metrics": "metrics",
}


def load(name):
    """Return the validator and the sample records of one format."""
    schema = json.loads((SCHEMAS / f"{FILES[name]}.schema.json").read_text(encoding="utf-8"))
    lines = (SAMPLES / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()
    return Draft202012Validator(schema), [json.loads(line) for line in lines]


@pytest.mark.parametrize("name", FILES)
def test_samples_are_accepted(name):
    validator, records = load(name)
    assert records
    for record in records:
        validator.validate(record)


@pytest.mark.parametrize(
    "name,change",
    [
        ("predictions", {"branch": "spoken"}),
        ("predictions", {"retrieval_method": "google"}),
        ("predictions", {"retrieved_passages": [{"passage_id": "p1", "rank": 0, "score": 1}]}),
        ("predictions", {"parsed_output": {"text": "Oui.", "action": "guess"}}),
        ("predictions", {"asr_source": {"run_id": "r1"}}),
        ("llm_cases", {"language": "de"}),
        ("knowledge", {"language": "de"}),
        ("metrics", {"metric": "accuracy"}),
        ("metrics", {"value": None, "unavailable_reason": None}),
        ("metrics", {"value": 0.5, "unavailable_reason": "Missing"}),
        ("metrics", {"unknown_field": 1}),
    ],
)
def test_malformed_records_are_rejected(name, change):
    validator, records = load(name)
    assert not validator.is_valid({**records[0], **change})
