import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { AudioPlayer } from "../components/AudioPlayer";
import { Status } from "../components/Status";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { Tabs } from "../components/ui/Tabs";
import { audioUrl, useApi } from "../lib/api";
import { ACTIONS } from "../lib/answers";

const KINDS = ["Documents", "Questions", "Recordings"];
// Two columns of each list. They are also its filters, except for the documents.
const COLUMNS = {
  Documents: [["version", "Version"], ["passageCount", "Passages"]],
  Questions: [["split", "Split"], ["action", "Expected"]],
  Recordings: [["validation", "Validation"], ["review", "Review"]],
};
const capital = (text) => text.charAt(0).toUpperCase() + text.slice(1);
const real = (records) => records.filter((r) => !r.fictional);
const plain = (text) => text.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "");

function buildRows(passages, cases, recordings, validation) {
  const documents = new Map();
  for (const p of passages) {
    if (!documents.has(p.doc_id)) {
      documents.set(p.doc_id, { id: p.doc_id, name: p.title, version: p.doc_version, url: p.source_url, passages: [] });
    }
    documents.get(p.doc_id).passages.push(p);
  }
  const checked = new Set(validation.length ? recordings.filter((r) => r.audio_sha256).map((r) => r.case_id) : []);
  const errors = validation.flatMap((v) => v.errors);
  return {
    Documents: [...documents.values()].map((d) => ({ ...d, passageCount: String(d.passages.length), search: d.passages.map((p) => p.section).join(" ") })),
    Questions: cases.map((c) => ({
      id: c.case_id, name: c.title, split: c.split, action: ACTIONS[c.expected_action], search: c.query_reference, question: c })),
    Recordings: recordings.map((r) => {
      const own = errors.filter((e) => e.case_id === r.case_id);
      const validity = own.length ? "Errors" : checked.has(r.case_id) ? "Valid" : "Not checked";
      return { id: r.case_id, name: String(r.reference_text || "No reference"), validation: validity,
        review: capital(String(r.review_status ?? "pending")), search: "", errors: own, recording: r };
    }),
  };
}

const TONES = { Valid: "success", Errors: "warning", Approved: "success" };

function PassageTexts({ passages }) {
  return passages.map((p) => (
    <details key={p.passage_id} className="border-t border-line py-3">
      <summary>{p.section || p.title}</summary>
      <p className="mt-2 whitespace-pre-line">{p.text}</p>
    </details>
  ));
}

function Facts({ items }) {
  return (
    <dl className="facts my-4">
      {items.map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value || "Not available"}</dd></div>)}
    </dl>
  );
}

function DocumentDetails({ row }) {
  return (
    <>
      <Facts items={[["Language", "French"], ["Version", row.version], ["Passages", row.passageCount]]} />
      <p className="mb-4"><a className="underline" href={row.url}>Open the guide</a> <span className="label">Service-Public.gouv.fr / DILA, Licence Ouverte 2.0</span></p>
      <PassageTexts passages={row.passages} />
    </>
  );
}

function QuestionDetails({ row, passages }) {
  const { question } = row;
  return (
    <>
      <p className="quote">{question.query_reference}</p>
      <Facts items={[["Split", row.split], ["Expected", row.action], ["Group", question.behavior_group],
        ["Must say", question.required_facts.join(", ") || "Nothing fixed"],
        ["Must not say", question.forbidden_claims.join(", ") || "Nothing fixed"]]} />
      <p className="label">Expected answer</p>
      <p className="mb-5">{question.expected_answer ?? "No fixed answer"}</p>
      <p className="label mb-2">Right passages</p>
      {question.gold_passage_ids.length
        ? <PassageTexts passages={passages.filter((p) => question.gold_passage_ids.includes(p.passage_id))} />
        : <p>None: the documents do not answer this question</p>}
    </>
  );
}

function RecordingDetails({ row }) {
  const { recording, errors } = row;
  return (
    <>
      <AudioPlayer audioUrl={audioUrl(row.id)} />
      <Facts items={[["Validation", row.validation], ["Review", row.review], ["Split", recording.split],
        ["Voice", recording.speaker_id], ["Duration", typeof recording.duration_s === "number" && `${recording.duration_s.toFixed(1)} s`],
        ["Source", recording.source]]} />
      {errors.length > 0 && (
        <ul className="note mb-4">{errors.map((e, i) => <li key={i}>{e.code} ({e.field})</li>)}</ul>
      )}
      <p className="label">Reference</p>
      <p className="quote">{recording.reference_text || "Not available: nobody wrote down what was said"}</p>
      {recording.transcripts_run_id && (
        <Button as={Link} className="mt-5 w-full justify-center" to={`/asr-analysis?${new URLSearchParams({ run: recording.transcripts_run_id, recording: row.id })}`}>Open ASR Analysis</Button>
      )}
    </>
  );
}

const DETAILS = { Documents: DocumentDetails, Questions: QuestionDetails, Recordings: RecordingDetails };

export default function DataQuality() {
  const [kind, setKind] = useState("Recordings");
  const [query, setQuery] = useState("");
  const [filters, setFilters] = useState({});
  const [selected, setSelected] = useState(null);
  const details = useRef(null);
  const parts = ["/api/passages", "/api/cases", "/api/recordings", "/api/validation"].map(useApi);

  const error = parts.find((p) => p.error)?.error;
  if (error || parts.some((p) => p.loading)) return <Status title="Data Quality" loading error={error} />;

  const [passages, cases, recordings] = parts.slice(0, 3).map((p) => real(p.data));
  const validation = parts[3].data;
  const rows = buildRows(passages, cases, recordings, validation);
  const general = validation.flatMap((v) => v.errors.filter((e) => !recordings.some((r) => r.case_id === e.case_id)).map((e) => ({ ...e, dataset: v.dataset })));
  const list = rows[kind];
  const shown = list.filter((row) => plain(`${row.id} ${row.name} ${row.search}`).includes(plain(query.trim()))
    && COLUMNS[kind].every(([field]) => !filters[field] || row[field] === filters[field]));
  const row = shown.find((r) => r.id === selected) ?? shown[0];
  const Details = DETAILS[kind];
  const label = (k) => `${k} ${rows[k].length}`;

  const open = (id) => {
    setSelected(id);
    if (window.matchMedia("(max-width: 1250px)").matches) details.current?.scrollIntoView({ block: "start" }); // below the list
  };

  return (
    <>
      <div className="page-head"><h1>Data Quality</h1><span className="label">Read only</span></div>
      <Tabs label="Data" options={KINDS.map(label)} value={label(kind)}
        onChange={(option) => { setKind(KINDS.find((k) => label(k) === option)); setQuery(""); setFilters({}); setSelected(null); }}>
        {kind === "Recordings" && general.map((e, i) => (
          <p key={i} role="alert" className="note mb-4">{e.dataset}, line {e.line}: {e.code} ({e.field})</p>
        ))}
        <div className="split">
          <Card>
            <div className="filters">
              <input type="search" aria-label={`Search ${kind.toLowerCase()}`} placeholder={`Search ${kind.toLowerCase()}`}
                value={query} onChange={(e) => setQuery(e.target.value)} />
              {kind !== "Documents" && COLUMNS[kind].map(([field, name]) => (
                <select key={field} aria-label={name} value={filters[field] ?? ""} onChange={(e) => setFilters({ ...filters, [field]: e.target.value })}>
                  <option value="">{name}: all</option>
                  {[...new Set(list.map((r) => r[field]))].sort((a, b) => a.localeCompare(b, "en", { numeric: true })).map((v) => <option key={v}>{v}</option>)}
                </select>
              ))}
            </div>
            <table>
              <thead><tr><th className="hide">ID</th><th>{kind.slice(0, -1)}</th>{COLUMNS[kind].map(([field, name]) => <th key={field}>{name}</th>)}</tr></thead>
              <tbody>
                {shown.map((r) => (
                  <tr key={r.id}>
                    <td className="mono hide whitespace-nowrap">{r.id}</td>
                    <td className="py-2"><button type="button" className="line-clamp-2" aria-current={r.id === row.id || undefined} onClick={() => open(r.id)}>{r.name}</button></td>
                    {COLUMNS[kind].map(([field]) => (
                      <td key={field} className="whitespace-nowrap">{kind === "Recordings" ? <Badge variant={TONES[r[field]]}>{r[field]}</Badge> : r[field]}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
            <p role="status" className="label mt-4">{shown.length} of {list.length} {kind.toLowerCase()}</p>
          </Card>
          <div ref={details} className="details">
            {row && (
              <Card>
                <CardHeader title={`${kind.slice(0, -1)} details`} action={<span className="mono">{row.id}</span>} />
                {kind !== "Recordings" && <h3 className="mb-3">{row.name}</h3>}
                <Details key={row.id} row={row} passages={passages} />
              </Card>
            )}
          </div>
        </div>
      </Tabs>
    </>
  );
}
