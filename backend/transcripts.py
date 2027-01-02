"""Compare each transcript of a run with what the person said. Nothing is written here."""
from backend import results
from quality_lab.evaluation.asr_metrics import align, corpus_metrics, normalize


def references(run_id):
    """Return {recording: (reference text, question)}."""
    folder = results.run_folders().get(run_id)
    if folder:
        return {row["case_id"]: (row["reference_text"], row.get("group_id"))
                for row in results.read(folder / "inputs.jsonl", False)}
    return {case["linked_audio_id"]: (case["query_reference"], case["case_id"])
            for case in results.read(results.SAMPLES / "llm_cases.jsonl", True)}


def compare(run_id):
    """One line per planned recording, and the rates of those that could be compared."""
    known, questions = references(run_id), {case["case_id"] for case in results.cases()}
    predictions = {p["case_id"]: p for p in results.run_records(run_id, "predictions") if p["branch"] == "asr"}
    answered = answers(run_id)
    rows, pairs = [], []
    for case_id in sorted({**known, **predictions} if run_id in results.run_folders() else predictions):
        prediction = predictions.get(case_id, {})
        reference, question = known.get(case_id, (None, None))
        heard = prediction.get("raw_output") if prediction.get("status") == "success" else None
        row = {"case_id": case_id, "question_id": question if question in questions else None,
               "answers_run_id": answered.get(case_id),
               "status": prediction.get("status", "missing"), "error_code": prediction.get("error_code"),
               "elapsed_s": prediction.get("elapsed_s"), "reference_text": reference, "transcript": heard,
               "wer": None, "cer": None, "alignment": None}
        if reference and normalize(reference) and heard is not None:
            pairs.append((reference, heard))
            rates = corpus_metrics(pairs[-1:])
            row.update(wer=rates["wer"], cer=rates["cer"],
                       alignment=align(normalize(reference).split(), normalize(heard).split()))
        rows.append(row)
    total = corpus_metrics(pairs)
    return {"planned": len(rows), "compared": len(pairs), "wer": total["wer"], "cer": total["cer"], "recordings": rows}


def answers(run_id):
    """Return {recording: newest run with an answer to its transcript}."""
    found = {}
    for run in results.runs():
        if run["kind"] == "experiment":
            for prediction in results.run_records(run["run_id"], "predictions"):
                source = prediction.get("asr_source") or {}
                if source.get("run_id") == run_id:
                    found.setdefault(source["case_id"], run["run_id"])
    return found


def newest_runs():
    """Return {recording: newest real run that has its transcript}."""
    found = {}
    for run in results.runs():
        if run["kind"] == "transcripts" and not run["fictional"]:
            for prediction in results.run_records(run["run_id"], "predictions"):
                found.setdefault(prediction["case_id"], run["run_id"])
    return found
