# T11: typed against spoken

Each question is answered typed, then from the transcript of each voice, with the three search
methods and the same settings.

| | Questions | Answers with two voices |
|---|---|---|
| `dev`, rehearsal | 21 | 21 × 3 inputs × 3 methods = 189 |
| `test`, final result | 9 | 9 × 3 inputs × 3 methods = 81 |

Together 270 answers. The free plan allows 100 calls and 200,000 tokens per day, and one answer
uses about 2,400 tokens, so both parts need about four days.

## Use

```
python -m quality_lab run --config configs/questions.json        # transcribe the dev recordings
python -m quality_lab experiment --asr-run RUN_ID                # start
python -m quality_lab experiment --resume EXPERIMENT_ID          # the next day
```

For the final result: `configs/questions-test.json`, then `experiment --asr-run RUN_ID --split test`.
Start it only when every setting is fixed: the program refuses a second start on the `test` questions.
It also refuses to start if a recording is missing.

## Stop and continue

- At the daily limit the program stops and prints the command to continue.
- An answer that was received is never asked again, even a bad one. Only a call without a reply
  (connection lost, timeout) is tried again.
- The list of conditions is saved before the first call. If the code, the questions, the passages,
  the prompt or the settings change, the program refuses to continue: start a new experiment, or go
  back to the commit in `run.json`. Do not update the project during an experiment.

## Result

`report.json` gives, per method, the typed and the spoken score and the loss in percentage points:

- `right_passage_given`: the search gave the model a gold passage.
- `expected_action`: the model answered, asked back or abstained as expected.

The unit is the question: two voices that read one question are averaged, not counted as two
questions. An empty transcript counts against the spoken input. If the transcription program itself
crashed or timed out, the experiment does not start: transcribe again first.

## Still missing

- Whether an answer is **correct** needs human ratings: two people on a sample, and their agreement.
- The relation between the loss and the WER, numbers and negations.
- No real run yet: it needs the 60 recordings.
