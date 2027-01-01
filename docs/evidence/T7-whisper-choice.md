# Whisper tiny or small for the spoken questions

Measured on 2027-01-01 on the reference PC (Celeron N5100): the 20 recordings in `data/lesmis` (166 s),
CPU int8, 4 threads, `beam_size` 1, French, compared with `validated_text`, normalization `fr-v2`.

| | tiny | small |
|---|---|---|
| Revision | `d90ca5f` | `536b066` |
| WER | 44.9 % (199 of 443 words) | 16.5 % (73 of 443) |
| CER | 19.8 % | 6.9 % |
| Time per recording, mean | 3.3 s | 22.2 s |
| Time / audio length | 0.40 | 2.67 |
| Process memory at the end | 136 MB | 352 MB |

**Choice: small.** With tiny, the experiment would mostly measure the errors of a weak recognizer. The 60
recordings need about 22 minutes, once. The choice was made before any recorded question was transcribed.

## Limits

- 20 sentences read from *Les Misérables*, with rare words. Everyday questions can give other values.
- A difference in writing counts as an error: "quarante-huit" and "1848".
- One run per model. Larger models were not tested.
