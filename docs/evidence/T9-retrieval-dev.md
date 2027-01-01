# Comparing BM25, dense and hybrid search (#43)

Measured on 1 January 2027 on the reference computer (Intel Celeron N5100, 4 cores, 32 GB RAM, Windows 11, CPU only).

**Dense search finds a useful passage for 14 of 20 questions, BM25 for 9. Hybrid search finds one for 16, but dense ranks it higher on average.**

These are development results, on typed questions. The 9 test questions have not been used.

| Method | Questions with a gold passage in the top 5 | Recall@5 | MRR | Median time per question |
|---|---|---|---|---|
| BM25 | 9 / 20 | 0.380 | 0.354 | 9 ms |
| Dense | 14 / 20 | 0.618 | 0.592 | 91 ms |
| Hybrid | 16 / 20 | 0.605 | 0.524 | 83 ms |

- **Recall@5:** share of the gold passages found in the first 5 results.
- **MRR:** average of 1 / rank of the first gold passage. A gold passage after rank 50 counts as 0.
- **Questions:** the 20 `dev` questions that have gold passages, out of 21.

## Cost

- Model files: 487 MB on disk.
- Loading the model: 4 s.
- Computing the vectors of the 813 passages: 330 s, only once. They are then kept in `artifacts/embeddings/`.
- Memory of the process at the end of the run, with the three methods loaded: 1.04 GB. The peak was not measured.

## Settings

- **Model:** `intfloat/multilingual-e5-small`, revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`, MIT license, ONNX on CPU. No passage reaches its limit of 512 tokens (longest: 421).
- **Fusion:** Reciprocal Rank Fusion with k = 60 over the first 50 results of each method. The values k = 10, 30, 60, 100 and 20, 50, 100 results were tried on `dev`: 15 or 16 questions found, MRR between 0.519 and 0.560. With 20 questions this is too close to choose a winner, so the usual k = 60 was kept.
- **Passages:** the 200-word limit was not compared with other sizes. New passages would get new IDs, so the gold passages would have to be labelled again.

## Limits

- 20 questions are few: one question changes the first column by 5 points. Hybrid's lead over dense is two questions, not a proof.
- Some guides repeat the same text for another situation. For Q-001 and Q-009, such a copy exists and is not counted as gold, because it is about theft instead of loss, or about people living abroad.
- Q-001 is not found by any method in the first 50 results.

## Run it again

After the Quick start of the main README:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-asr.lock
.\.venv\Scripts\python.exe scripts/download_embedding_model.py
.\.venv\Scripts\python.exe -m quality_lab evaluate-retrieval --output artifacts/retrieval-dev.json
```

On Windows, use a short folder path: in a very long one, `onnxruntime` fails to load.

To search by hand:

```powershell
.\.venv\Scripts\python.exe -m quality_lab search "Combien coûte un passeport ?" --method hybrid
```
