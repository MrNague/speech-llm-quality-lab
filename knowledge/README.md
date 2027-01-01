# Knowledge base

40 French public guides about identity documents, housing and work.

**Source:** [Service-Public.gouv.fr](https://www.service-public.gouv.fr) / DILA, archive of 19 December 2026, reused under the [Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/).

The texts were split into passages for this project. They may be out of date: always check the official page given in `source_url`.

| File | Content |
|---|---|
| `source.json` | Where the archive comes from and its SHA-256 |
| `selection.json` | IDs of the 40 selected guides |
| `passages.jsonl` | 813 passages, one per line |

To rebuild the passages from the original archive:

`python -m quality_lab.retrieval.documents path/to/vosdroits-2026-12-19.zip`


## How the passages are split

- A passage never mixes two sections or two situations of a guide.
- Maximum size: 200 words. Median: 55 words. Shortest: 6 words.
- No overlap: each passage keeps its section titles, so it can be understood alone.
- Tables are written row by row, as `header : value`.

The 200-word limit is a starting choice. It has not been compared with other sizes: new passages would need new gold labels.
