import { useApi } from "./api";

export const METHODS = [
  { value: "bm25", label: "BM25" },
  { value: "dense", label: "Dense" },
  { value: "hybrid", label: "Hybrid" },
];
export const methodLabel = (value) => METHODS.find((m) => m.value === value)?.label ?? value;
export const ACTIONS = { answer: "Answers", clarify: "Asks back", abstain: "Says it does not know" };

/** One question can have nine answers in a run: this names one of them. */
export const keyOf = (p) => [p.case_id, p.branch, p.retrieval_method, p.asr_source?.case_id].join("|");

const byId = (records, field) => Object.fromEntries((records ?? []).map((r) => [r[field], r]));

/** A run with answers and all that is needed to show it. Without `runId`: the newest real one, or the sample. */
export function useAnswers(runId, kinds = ["experiment", "answers"]) {
  const all = useApi("/api/runs");
  const runs = (all.data ?? []).filter((r) => kinds.includes(r.kind) || r.kind === "damaged");
  const readable = runs.filter((r) => r.kind !== "damaged");
  const run = readable.find((r) => r.run_id === runId) ?? readable.find((r) => !r.fictional) ?? readable[0];
  const predictions = useApi(run ? `/api/runs/${run.run_id}/predictions` : null);
  const asrRun = predictions.data?.find((p) => p.asr_source)?.asr_source.run_id;
  const transcripts = useApi(asrRun ? `/api/runs/${asrRun}/predictions` : null);
  const cases = useApi("/api/cases");
  const passages = useApi("/api/passages");
  const parts = [all, predictions, cases, passages]; // without its transcripts, a run can still be read

  return {
    loading: transcripts.loading || parts.some((p) => p.loading),
    error: parts.find((p) => p.error)?.error,
    runs, run,
    predictions: predictions.data ?? [],
    cases: byId(cases.data, "case_id"),
    passages: byId(passages.data, "passage_id"),
    transcripts: byId(transcripts.data, "case_id"),
  };
}

/** The words that the search received: the typed question or its transcript. */
export const queryOf = (p, cases, transcripts) =>
  p.branch === "exact_text" ? cases[p.case_id]?.query_reference : transcripts[p.asr_source?.case_id]?.raw_output;

const words = (text) => (text ?? "").toLowerCase().match(/[\p{L}\p{N}]+/gu)?.join(" ") ?? "";
const hasGold = (p, question) => question.gold_passage_ids.some((id) => p.retrieved_passage_ids.includes(id));

/** One real transcription error, if possible one that lost the right passage. */
export function findError({ predictions, cases, transcripts }) {
  const wrong = predictions.filter((p) => p.branch === "asr_transcript" && cases[p.case_id] && queryOf(p, cases, transcripts)
    && words(queryOf(p, cases, transcripts)) !== words(cases[p.case_id].query_reference));
  const costly = wrong.find((p) => !hasGold(p, cases[p.case_id]) && predictions.some((typed) =>
    typed.branch === "exact_text" && typed.case_id === p.case_id && typed.retrieval_method === p.retrieval_method
    && hasGold(typed, cases[p.case_id])));
  return costly ?? wrong[0];
}
