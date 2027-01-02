# Les Misérables corpus

20 short French recordings (166 s, one reader) with what the reader says. They are used to compare speech recognition models.

## Use it

```
python scripts/prepare_lesmis.py
```

This reads the originals and writes 16 kHz, mono, 16-bit copies with `audio_manifest.jsonl` to `data/local/lesmis/`.
It then runs the same checks as `quality_lab validate`. It needs NumPy (`requirements-dev.lock`).

| File | Content |
|---|---|
| `data/lesmis/*.wav` | Originals: 22.05 kHz, 32-bit float, mono. Never changed |
| `data/labels/lesmis_validation.csv` | The reference: `validated_text` is what is said, `review_status` the result of the listening |
| `data/labels/lesmis_validation.xlsx` | First version of the labels. Not used by the code |

## Choices

- **Category `literary`:** the other categories describe everyday questions.
- **Split `dev`, one group:** the recordings already helped to choose the Whisper model, so they can never be a final test.
- **Review `approved`:** Pascal confirmed on 2027-01-02 that the team listened to the recordings again. Names and dates of the listeners were not recorded.

## Origin

- **Text:** Victor Hugo, *Les Misérables*, tome 5, book 1, chapter 1. Public domain.
- **Audio:** probably from [CSS10](https://github.com/Kyubyong/css10), French part. CSS10 cuts this tome, read by Gilles G. Le Blanc for [LibriVox](https://librivox.org/les-miserables-tome-5-jean-valjean-by-victor-hugo/), into short clips at [22 kHz](https://arxiv.org/abs/1903.11269). The chapter and the sample rate match. The files were not compared with CSS10.
- **Rights:** LibriVox says that its recordings are public domain in the USA, and asks people elsewhere to check their own law. The CSS10 repository has the Apache 2.0 license; we found no statement that it covers the audio.

**To confirm by the person who added the files (Michel):** that they come from CSS10. Until then the manifest says `publication_allowed: false`.
