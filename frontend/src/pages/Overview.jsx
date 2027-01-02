import { Link } from "react-router-dom";
import { AudioPlayer } from "../components/AudioPlayer";
import { DiffText } from "../components/DiffText";
import { Status } from "../components/Status";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { SampleLabel } from "../components/ui/SampleLabel";
import { audioUrl, useApi } from "../lib/api";
import { METHODS, findError, keyOf, queryOf, useAnswers } from "../lib/answers";
import { percent } from "../lib/percent";
import { runName } from "../lib/runName";

const real = (records) => records?.filter((r) => !r.fictional) ?? [];
const points = (loss) => (loss === 0 ? "0 pp" : `${loss > 0 ? "−" : "+"}${Math.abs(loss).toFixed(1)} pp`);

/** Both sources as { title, questions, rows }: the report of a real experiment, or the sample scores. */
function comparison(run, report, metrics) {
  if (report) {
    const found = METHODS.map((m) => ({ ...m, ...report.methods[m.value]?.right_passage_given }));
    return {
      title: "Right passage given to the model", questions: found[0].questions,
      rows: found.map((r) => ({ label: r.label, typed: r.typed_percent, spoken: r.spoken_percent })),
    };
  }
  if (!run.fictional || !metrics) return null;
  const value = (method, branch) => {
    const found = metrics.find((m) => m.metric === "recall_at_5" && m.retrieval_method === method && m.branch === branch);
    return found?.value == null ? undefined : 100 * found.value;
  };
  return {
    title: "Right passage found in top 5", questions: metrics[0]?.question_count,
    rows: METHODS.map((m) => ({ label: m.label, typed: value(m.value, "exact_text"), spoken: value(m.value, "asr_transcript") })),
  };
}

function Bar({ tone, value }) {
  if (value === undefined) return <p className="label">Not available</p>;
  return (
    <div className="track">
      <div className={`bar bar-${tone} ${value < 25 ? "short" : ""}`} style={{ width: `${value}%` }}>
        <span><span className="sr-only">{tone} </span>{value.toFixed(0)}%</span>
      </div>
    </div>
  );
}

export default function Overview() {
  const answers = useAnswers(null, ["experiment"]); // typed and spoken
  const { loading, error, run, cases, passages, transcripts } = answers;
  const report = useApi(run ? `/api/runs/${run.run_id}/report` : null);
  const metrics = useApi(run?.fictional ? `/api/runs/${run.run_id}/metrics` : null);
  const recordings = useApi("/api/recordings");
  const runs = useApi("/api/runs");
  const latest = runs.data?.find((r) => !r.fictional && ["experiment", "answers"].includes(r.kind));
  const transcribed = runs.data?.find((r) => !r.fictional && r.kind === "transcripts" && (run?.fictional || r.run_id === run?.config?.asr_run));
  const damaged = runs.data?.filter((r) => r.kind === "damaged").length;
  const compared = useApi(transcribed ? `/api/runs/${transcribed.run_id}/transcripts` : null);
  const given = useApi(latest ? `/api/runs/${latest.run_id}/predictions` : null);
  const ratings = useApi(latest ? `/api/runs/${latest.run_id}/ratings` : null);

  const parts = [report, metrics, recordings, runs, given, ratings];
  const problem = error ?? parts.find((p) => p.error)?.error;
  const title = "What does a transcription error cost?";
  if (loading || parts.some((p) => p.loading) || problem || !run) {
    return <Status title={title} loading={loading || parts.some((p) => p.loading)} error={problem}>No experiment yet</Status>;
  }

  const chart = comparison(run, report.data, metrics.data);
  const example = findError(answers);
  const documents = new Set(real(Object.values(passages)).map((p) => p.doc_id)).size;
  const rated = new Set((ratings.data ?? []).map(keyOf)).size;
  const toRate = (given.data ?? []).filter((p) => p.status === "success").length;

  return (
    <>
      <div className="page-head">
        <h1>{title}</h1>
        <Button as={Link} to={`/end-to-end?run=${run.run_id}`}>Open the comparison</Button>
      </div>
      <div className="stack">
        {damaged > 0 && <p role="alert" className="note">{damaged} {damaged === 1 ? "run" : "runs"} cannot be read. The values may come from an older one.</p>}
        <div className="split">
          <Card>
            <CardHeader title={chart?.title ?? "Written against spoken"} action={run.fictional && <SampleLabel />} />
            {chart ? (
              <>
                <p className="legend mb-4"><span>Written question</span><span>Spoken question, transcribed</span></p>
                {chart.rows.map(({ label, typed, spoken }) => (
                  <div key={label} className="bars">
                    <b>{label}</b>
                    <div><Bar tone="written" value={typed} /><Bar tone="spoken" value={spoken} /></div>
                    <span className="loss">{typed === undefined || spoken === undefined ? "" : points(typed - spoken)}</span>
                  </div>
                ))}
                <p className="label mt-3">{chart.questions} questions. pp: percentage points lost or won when the question is spoken.</p>
                <p className="label">{[runName(run), run.scope].filter(Boolean).join(" · ")}</p>
              </>
            ) : <p>Not available: the experiment is not complete yet.</p>}
          </Card>
          <Card>
            <h2>Project status</h2>
            <dl className="facts mt-4">
              <div><dt>Documents</dt><dd>{documents}</dd></div>
              <div><dt>Questions</dt><dd>{real(Object.values(cases)).length}</dd></div>
              <div><dt>Recordings checked</dt><dd>{real(recordings.data).filter((r) => r.review_status === "approved").length}</dd></div>
              <div><dt>Transcription errors (WER)</dt><dd>{percent(compared.data?.wer)}</dd></div>
              {compared.data && <div><dt>Recordings in this WER</dt><dd>{compared.data.compared} of {compared.data.planned}</dd></div>}
              <div><dt>Answers rated, latest run</dt><dd>{latest ? `${rated} of ${toRate}` : "Not available"}</dd></div>
            </dl>
          </Card>
        </div>
        {example && (
          <Card>
            <CardHeader title="One transcription error" action={run.fictional && <SampleLabel />} />
            <AudioPlayer audioUrl={audioUrl(example.asr_source.case_id)} />
            <div className="mt-4">
              <DiffText reference={cases[example.case_id].query_reference} prediction={queryOf(example, cases, transcripts) ?? ""} />
              <p className="label mt-2">Struck through: said. Next to it: heard.</p>
            </div>
          </Card>
        )}
      </div>
    </>
  );
}
