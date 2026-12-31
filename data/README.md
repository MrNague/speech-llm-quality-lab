Real recordings belong in local/ (excluded from git). AP1 fixtures live under tests/fixtures/generated/.

## Question set

`questions.jsonl` contains 30 French questions about the guides in `knowledge/`: 10 on identity documents, 10 on housing and 10 on work. Each line follows the `llm_cases` schema.

### Expected behavior

| `expected_action` | Questions | Meaning |
|---|---|---|
| `answer` | 25 | The guides contain the answer |
| `clarify` | 2 | Information is missing: ask the user |
| `abstain` | 3 | The guides do not contain the answer |

### Gold passages

`gold_passage_ids` lists the passages that support the expected answer. Several guides repeat the same rule, so one of them can be enough. Unless the question says otherwise, the person is an adult living in mainland France.

### Development and test

- 21 `dev` questions: used to choose settings.
- 9 `test` questions: used only for the final result, never for tuning.

The test questions were drawn at random before any measurement: for each topic, one `clarify` or `abstain` question and two `answer` questions.

### Limits

- The questions still need a review by a second person.
- The set is small: one test question changes a score by about 11 points.
