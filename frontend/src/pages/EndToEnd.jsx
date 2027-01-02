import { Link, useSearchParams } from "react-router-dom";
import { AnswerText } from "../components/AnswerText";
import { AudioPlayer } from "../components/AudioPlayer";
import { DiffText } from "../components/DiffText";
import { PassageList } from "../components/PassageList";
import { RunPicker, Sources } from "../components/RunPicker";
import { Status } from "../components/Status";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Segmented } from "../components/ui/Segmented";
import { audioUrl } from "../lib/api";
import { METHODS, keyOf, queryOf, useAnswers } from "../lib/answers";

const SIDES = [
  { tone: "written", name: "Written", title: "Written question", missing: "This run has no written answer for this method." },
  { tone: "spoken", name: "Spoken", title: "Transcribed question", missing: "Not available: this run has no spoken answer for this question and method." },
];

export default function EndToEnd() {
  const [params, setParams] = useSearchParams();
  const answers = useAnswers(params.get("run"));
  const { loading, error, runs, run, predictions, cases, passages, transcripts } = answers;
  if (loading || error || !predictions.length) {
    return <Status title="End-to-End" loading={loading} error={error}>No answers yet</Status>;
  }

  const caseIds = [...new Set(predictions.map((p) => p.case_id))];
  const caseId = caseIds.includes(params.get("case")) ? params.get("case") : caseIds[0];
  const ofCase = predictions.filter((p) => p.case_id === caseId);
  const available = new Set(ofCase.map((p) => p.retrieval_method));
  const method = [params.get("method"), "hybrid", ...available].find((m) => available.has(m));
  const shown = ofCase.filter((p) => p.retrieval_method === method);
  const typed = shown.find((p) => p.branch === "exact_text");
  const takes = shown.filter((p) => p.branch === "asr_transcript");
  const spoken = takes.find((p) => p.asr_source?.case_id === params.get("voice")) ?? takes[0];
  const question = cases[caseId];
  const reference = question?.query_reference ?? "";
  const transcript = spoken && queryOf(spoken, cases, transcripts);
  const toRate = [spoken, typed].find((p) => p?.status === "success");
  const sides = SIDES.map((side, i) => ({ ...side, prediction: [typed, spoken][i] }));

  const choose = (change) => setParams(
    { run: run.run_id, case: caseId, method, ...(spoken && { voice: spoken.asr_source?.case_id ?? "" }), ...change }, { replace: true });

  return (
    <>
      <div className="page-head">
        <h1>End-to-End</h1>
        <Segmented label="Search method" value={method} onChange={(value) => choose({ method: value })}
          options={METHODS.map((m) => ({ ...m, disabled: !available.has(m.value) }))} />
      </div>
      <div className="stack">
        <Card>
          <div className="flex flex-wrap items-center gap-4">
            <RunPicker runs={runs} run={run} onChange={(id) => setParams({ run: id }, { replace: true })} />
            <select aria-label="Question" value={caseId} onChange={(e) => choose({ case: e.target.value, voice: "" })}>
              {caseIds.map((id) => <option key={id} value={id}>{id} · {cases[id]?.title ?? "Unknown question"}</option>)}
            </select>
            {takes.length > 1 && (
              <Segmented label="Recording" value={spoken.asr_source.case_id} onChange={(voice) => choose({ voice })}
                options={takes.map((p) => p.asr_source.case_id)} />
            )}
          </div>
          <div className="mt-4">
            {spoken ? <AudioPlayer audioUrl={audioUrl(spoken.asr_source.case_id)} /> : <p className="label">No recording in this run</p>}
          </div>
        </Card>

        <div className="pair">
          {sides.map(({ tone, title }) => (
            <Card key={title} tone={tone}>
              <h2 className={tone === "written" ? "text-written-text" : "text-spoken-text"}>{title}</h2>
              {tone === "written" || transcript
                ? <DiffText reference={reference} prediction={transcript || reference} side={tone} />
                : <p className="label mt-2">Not available</p>}
            </Card>
          ))}
          {sides.map(({ tone, name, prediction, missing }) => (
            <Card key={`answer-${tone}`} tone={tone}>
              <div className="between mb-2"><h3>Generated answer</h3><span className="label">{name}</span></div>
              {prediction ? <AnswerText prediction={prediction} /> : <p className="label">{missing}</p>}
            </Card>
          ))}
          {sides.map(({ tone, name, prediction, missing }) => (
            <Card key={`passages-${tone}`} tone={tone}>
              <div className="between mb-3"><h3>Retrieved passages</h3><span className="label">{name}</span></div>
              {prediction
                ? <PassageList items={prediction.retrieved_passages ?? []} passages={passages}
                    cited={prediction.parsed_output?.cited_passage_ids} expected={question?.gold_passage_ids} />
                : <p className="label">{missing}</p>}
            </Card>
          ))}
        </div>

        <div className="between">
          <div>
            <p className="label">Scores cannot be compared between methods.</p>
            <Sources run={run} />
          </div>
          {toRate && (
            <Button as={Link} to={`/llm-review?${new URLSearchParams({ run: run.run_id, answer: keyOf(toRate) })}`}>
              Rate the {toRate === spoken ? "spoken" : "written"} answer
            </Button>
          )}
        </div>
      </div>
    </>
  );
}
