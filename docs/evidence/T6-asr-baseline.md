# First baseline: Whisper tiny and small

Measured on 2027-01-02 on the reference PC (Celeron N5100) with `quality_lab run`: 20 recordings of
*Les Misérables* (166 s), converted by `scripts/prepare_lesmis.py`. CPU int8, 4 threads, `beam_size` 1, French.

| | tiny | small |
|---|---|---|
| Revision | `d90ca5f` | `536b066` |
| Transcribed | 20 of 20 | 20 of 20 |
| Technical failures | 0 | 0 |
| WER, normalized (`fr-v2`) | 42.0 % (186 of 443 words) | **17.8 %** (79 of 443) |
| WER, raw text | 45.9 % | 24.6 % |
| CER, normalized | 18.4 % | 7.6 % |
| CER, raw text | 20.2 % | 9.0 % |
| Time / audio length, PC busy | 1.19 | 3.53 |
| Time / audio length, PC free (2027-01-01) | 0.40 | 2.67 |
| Longest recording, PC busy | 31 s | 51 s |

The times of 2027-01-02 are too high to compare models: the run had a low priority, next to other programs.
The first measurement (`T7-whisper-choice.md`) used the original files and gave 44.9 % and 16.5 %. The choice stays: small.

Run it again:

```
python scripts/prepare_lesmis.py
python -m quality_lab run --config configs/lesmis-tiny.json
python -m quality_lab run --config configs/lesmis-small.json
```

## Errors of small and their effect

Judged by one person from the text, without listening. A second person should check them.

| Recording | Said | Heard | Effect on the meaning |
|---|---|---|---|
| 0017 | Fex urbis, lex orbis | Faites-vous le bonheur, le bonheur | **Critical.** Latin becomes an invented French sentence |
| 0016 | tous ces misérables | tous ces mis-arabes | **Critical.** Other people are named |
| 0019 | L'homme probe s'y dévoue | L'homme probe-t-il-est-il-est-vous | **Critical.** The action is lost |
| 0020 | comme il la vénère | comme il l'avait nair | **Critical.** The verb is lost |
| 0018 | qui souffre et qui saigne | qui souffrent et qui singent | **Serious.** Another verb |
| 0014 | la canaille suivait | la cannais suiva | **Serious.** The word does not exist, the sentence can be guessed |
| 0004 | juin quarante-huit | juin 1848 | **None.** Same year, but three wrong words in the WER |

Also seen: word endings that sound the same ("règnent", "règne") count as errors and change little. No negation was lost.
For the spoken questions, rare words, names and foreign words are the main risk.

## Technical failures are not recognition errors

- A recording that fails has the status `timeout`, `inference_error` or `skipped` and an error code. It does not enter WER or CER. It lowers the coverage.
- A recording that was transcribed badly has the status `success` and counts in WER and CER.

## Limits of a run, tested with the real tiny model

| Test | Result |
|---|---|
| Time limit of 0.5 s for a transcription | The process is stopped. This recording is `timeout`, all later ones `skipped`, the run `failed` |
| Time limit of 0.5 s for loading the model | All recordings `skipped`, the run `failed` |
| Interrupted after the first transcript | The run is `failed`, the first transcript is kept |

No process was left after any of the three tests. There is no queue: one run transcribes one recording after the other.

**To know:** one timeout ends the transcription of the whole run. The real limit is 120 s, and the slowest recording
took 51 s on a busy PC. Close other programs before the spoken questions are transcribed.

## Limits

- 20 short sentences by one reader of an audiobook do not represent French speech in general.
- The text is from 1862 and has rare words. Everyday questions can give other values.
- One run per model.
