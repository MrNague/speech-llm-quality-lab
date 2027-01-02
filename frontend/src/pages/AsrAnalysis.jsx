import { Link, useSearchParams } from "react-router-dom";
import { AudioPlayer } from "../components/AudioPlayer";
import { DiffText } from "../components/DiffText";
import { RunPicker } from "../components/RunPicker";
import { Status } from "../components/Status";
import { ErrorKinds, WordAlignment } from "../components/WordAlignment";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { audioUrl, useApi } from "../lib/api";
import { percent } from "../lib/percent";

function problemOf(row) {
  if (row.status === "missing") return "Not transcribed: the run stopped before this recording.";
  if (row.status !== "success") return `The transcription failed (${row.error_code ?? row.status}).`;
  if (!row.reference_text) return "No reference: nobody wrote down what was said.";
  return row.alignment ? null : "This reference cannot be compared.";
}

export default function AsrAnalysis() {
  const [params, setParams] = useSearchParams();
  const all = useApi("/api/runs");
  const runs = (all.data ?? []).filter((r) => r.kind === "transcripts" || r.kind === "damaged");
  const readable = runs.filter((r) => r.kind === "transcripts");
  const run = readable.find((r) => r.run_id === params.get("run")) ?? readable.find((r) => !r.fictional) ?? readable[0];
  const result = useApi(run ? `/api/runs/${run.run_id}/transcripts` : null);

  if (!run) return <Status title="ASR Analysis" loading={all.loading} error={all.error}>No transcripts yet</Status>;

  return (
    <>
      <div className="page-head">
        <h1>ASR Analysis</h1>
        <RunPicker runs={runs} run={run} onChange={(id) => setParams({ run: id }, { replace: true })} />
      </div>
      {result.data?.recordings.length
        ? <Transcripts run={run} result={result.data} params={params} setParams={setParams} />
        : <Card>{result.error ? <p role="alert">{result.error}</p> : <p role="status">{result.loading ? "Loading…" : "No transcripts yet"}</p>}</Card>}
    </>
  );
}

function Transcripts({ run, result, params, setParams }) {
  const { compared, planned, wer, cer, recordings: rows } = result;
  const wanted = params.get("recording");
  const found = rows.find((r) => r.case_id === wanted);
  const row = found ?? rows[0];
  const problem = problemOf(row);
  const errors = row.alignment?.filter(([said, heard]) => said !== heard).length;

  return (
    <div className="stack">
      {run.status !== "completed" && (
        <p role="alert" className="note">This run is not complete ({run.load_error ?? run.status}). Its rates only cover the recordings that worked.</p>
      )}
      <Card>
        <div className="between mb-4">
          <select aria-label="Recording" value={row.case_id}
            onChange={(e) => setParams({ run: run.run_id, recording: e.target.value }, { replace: true })}>
            {rows.map((r) => (
              <option key={r.case_id} value={r.case_id}>{r.case_id} · {problemOf(r) ? "no result" : percent(r.wer)}</option>
            ))}
          </select>
          <span className="mono">{run.model_id}</span>
        </div>
        {wanted && !found && <p role="alert" className="note mb-4">{wanted} is not in this run. This is another recording.</p>}
        <AudioPlayer audioUrl={audioUrl(row.case_id)} />
      </Card>

      <div className="split">
        <Card>
          <CardHeader title="Word alignment" action={errors !== undefined && <span className="label">{errors} {errors === 1 ? "error" : "errors"}</span>} />
          {problem ? <p className="note">{problem}</p> : (
            <>
              <p className="label mb-3">Above: said. Below: heard. Compared in small letters and without punctuation.</p>
              <WordAlignment pairs={row.alignment} />
            </>
          )}
          <p className="label mt-5">Reference</p>
          {row.reference_text
            ? <DiffText reference={row.reference_text} prediction={row.transcript ?? row.reference_text} side="written" />
            : <p>Not available</p>}
          <p className="label mt-4">Transcript</p>
          <div className="mb-4">
            {row.transcript !== null
              ? <DiffText reference={row.reference_text ?? row.transcript} prediction={row.transcript} side="spoken" />
              : <p>Not available</p>}
          </div>
          {row.alignment && <ErrorKinds pairs={row.alignment} />}
        </Card>

        <Card>
          <h2>This recording</h2>
          <div className="numbers mt-4">
            <div><span className="label">WER</span><b>{row.wer === null ? "–" : percent(row.wer)}</b></div>
            <div><span className="label">CER</span><b>{row.cer === null ? "–" : percent(row.cer)}</b></div>
          </div>
          <dl className="facts">
            <div><dt>Error severity</dt><dd>Not available</dd></div>
            <div><dt>Time</dt><dd>{row.elapsed_s == null ? "Not available" : `${row.elapsed_s.toFixed(1)} s`}</dd></div>
          </dl>
          <h2 className="mt-6">Whole run</h2>
          <dl className="facts mt-3">
            <div><dt>WER</dt><dd>{percent(wer)}</dd></div>
            <div><dt>CER</dt><dd>{percent(cer)}</dd></div>
            <div><dt>Recordings compared</dt><dd>{compared} of {planned}</dd></div>
          </dl>
          <p className="label mt-3">WER: share of wrong words. CER: share of wrong letters.</p>
          {row.answers_run_id && row.question_id && (
            <Button as={Link} className="mt-5 w-full justify-center"
              to={`/end-to-end?${new URLSearchParams({ run: row.answers_run_id, case: row.question_id, voice: row.case_id })}`}>
              View End-to-End
            </Button>
          )}
        </Card>
      </div>
    </div>
  );
}
