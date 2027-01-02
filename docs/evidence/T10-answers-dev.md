# T10: first answers on the development questions

Run of 2027-01-01, commit `a2de708`: 21 typed `dev` questions, hybrid search, 5 passages,
`openai/gpt-oss-120b` on Groq's free plan, low effort, prompt `v1` (`c9691022c5a6`).
The `test` questions were not used.

| Measure | Result |
|---|---|
| Valid answers (format and citations) | 21 of 21 |
| Expected action (answer, clarify, abstain) | 17 of 21 |
| Correct content, read by hand | 15 of 21 |
| Median answer time | 0.64 s |
| Tokens, all questions | 31,484 |
| Cost | 0 EUR |

## The six wrong answers

| Question | Cause | What happened |
|---|---|---|
| Q-001, Q-003 | search | No right passage in the first 5. The model abstained. |
| Q-008 | search | No right passage. The model gave the steps for a theft abroad and never named the police. |
| Q-027 | search | No right passage. The model asked for the type of contract. |
| Q-005 | model | The passage says the card must be collected "personnellement". The model abstained. |
| Q-015 | model | The passage allows a dog, except dangerous ones. The model said the landlord may forbid it. |

With a right passage in the first 5 (16 questions), 14 answers are correct. The search is the
main cause of errors.

## Ten passages instead of five

Second run, same questions, model and prompt (commit `9f96b31`, only `passages_per_question` changed):

| Measure | 5 passages | 10 passages |
|---|---|---|
| Right passage among those given | 16 of 20 | 17 of 20 |
| Valid answers | 21 of 21 | 21 of 21 |
| Correct content, read by hand | 15 of 21 | 18 of 21 |
| Tokens, all questions | 31,484 | 50,643 |

- Now correct: Q-005, Q-008, Q-015 and Q-027. Q-015 is right but hesitant. Q-027 mentions the notice
  period without a gold passage.
- Now wrong: Q-002. The model answered "27 février 2027". The passage only says 2027, so the day is invented.
- Still wrong: Q-001 and Q-003. The right passage is not in the first 10 either.

`configs/answers.json` now uses 10 passages. The choice was made on `dev` only. The 180 answers of the
final experiment need about 430,000 tokens, so about three days on the free plan.

The citation check did not catch the invented day: it checks that the cited passage was given, not that
the passage supports every detail.

## Limits

- One reader, the AI assistant that wrote the code, judged the content. No person has checked it.
- Answers that are right but incomplete count as correct: Q-002 (minors), Q-009 (Paris is described
  first, although the city is unknown) and Q-028 (a company agreement can change the rate).
- One run per setting, 21 questions: differences of one or two answers mean little.
