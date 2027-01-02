import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { AnswerText } from "../components/AnswerText";
import { PassageList } from "../components/PassageList";
import { RunPicker, Sources } from "../components/RunPicker";
import { Status } from "../components/Status";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { Segmented } from "../components/ui/Segmented";
import { saveRating, useApi } from "../lib/api";
import { ACTIONS, keyOf, methodLabel, queryOf, useAnswers } from "../lib/answers";

// The rubric v1 of backend/README.md, in short.
const CRITERIA = [
  ["correctness", "Correctness", "Says the same as the expected answer"],
  ["groundedness", "Groundedness", "The cited passages support every statement"],
  ["appropriate_behavior", "Appropriate behavior", "Right to answer, to ask back or to say it does not know"],
  ["instruction_following", "Instruction following", "French, short, clear and about the question"],
];
const EMPTY = { criteria: {}, rationale: "" };

function storedReviewer() {
  try { return localStorage.reviewer ?? ""; } catch { return ""; }
}

/** Ratings that are not saved yet stay until the tab is closed, also when another page is open. */
function storedDrafts() {
  try { return JSON.parse(sessionStorage.drafts ?? "{}"); } catch { return {}; }
}

export default function LlmReview() {
  const [params, setParams] = useSearchParams();
  const { loading, error, runs, run, predictions, cases, passages, transcripts } = useAnswers(params.get("run"));
  const [reviewer, setReviewer] = useState(storedReviewer);
  const [drafts, setDrafts] = useState(storedDrafts);
  useEffect(() => {
    try { sessionStorage.drafts = JSON.stringify(drafts); } catch { /* Storage is blocked: kept on this page only. */ }
  }, [drafts]);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState(null);
  const validReviewer = /^[a-z0-9]{2,20}$/.test(reviewer);
  // Only the own ratings: reading the other reviewer's first would make the agreement worthless.
  const ratings = useApi(run && validReviewer ? `/api/runs/${run.run_id}/ratings?reviewer_id=${reviewer}` : null);

  const answers = predictions.filter((p) => p.status === "success");
  if (loading || error || !answers.length) {
    return <Status title="LLM Review" loading={loading} error={error}>No answers to rate yet</Status>;
  }

  const saved = Object.fromEntries((ratings.data ?? []).map((r) => [keyOf(r), r]));
  const wanted = params.get("answer");
  const found = answers.findIndex((p) => keyOf(p) === wanted);
  const index = Math.max(0, found);
  const answer = answers[index];
  const key = keyOf(answer);
  const draftKey = `${run.run_id}|${reviewer}|${key}`;
  const draft = drafts[draftKey] ?? saved[key] ?? EMPTY;
  const question = cases[answer.case_id];
  const cited = answer.parsed_output.cited_passage_ids ?? [];
  const ranked = (ids) => ids.map((id) => answer.retrieved_passages?.find((p) => p.passage_id === id) ?? { passage_id: id });

  const complete = CRITERIA.every(([name]) => draft.criteria[name] !== undefined) && draft.rationale.trim();
  const changed = Boolean(drafts[draftKey]);
  const ready = Boolean(validReviewer && ratings.data && !run.fictional && !saving);
  const shownMessage = message?.draftKey === draftKey ? message : null;
  let hint = saved[key] && !changed ? "Saved" : "All four scores and a reason are needed";
  if (run.fictional) hint = "Sample data cannot be rated";
  else if (!validReviewer) hint = "Enter your reviewer code first";
  else if (ratings.error) hint = ratings.error;
  else if (changed && complete) hint = "Not saved yet";

  const edit = (change) => {
    setMessage(null);
    setDrafts({ ...drafts, [draftKey]: { criteria: draft.criteria, rationale: draft.rationale, ...change } });
  };
  const open = (i) => {
    setMessage(null);
    setParams({ run: run.run_id, answer: keyOf(answers[i]) }, { replace: true });
  };
  const next = () => {
    const after = answers.map((_, i) => (index + 1 + i) % answers.length);
    open(after.find((i) => !saved[keyOf(answers[i])] && i !== index) ?? after[0]);
    document.getElementById("main").focus();
    window.scrollTo(0, 0);
  };
  const save = async () => {
    setSaving(true);
    setMessage(null);
    try {
      await saveRating(run.run_id, {
        case_id: answer.case_id, branch: answer.branch, retrieval_method: answer.retrieval_method ?? null,
        asr_source: answer.asr_source ?? null, reviewer_id: reviewer, criteria: draft.criteria,
        rationale: draft.rationale, supersedes: saved[key]?.rating_id ?? null,
      });
      setDrafts((all) => ({ ...all, [draftKey]: undefined }));
      setMessage({ draftKey, text: "Rating saved" });
    } catch (problem) {
      setMessage({ draftKey, text: problem.message, failed: true });
    }
    ratings.reload();
    setSaving(false);
  };

  return (
    <>
      <div className="page-head">
        <h1>LLM Review</h1>
        <RunPicker runs={runs} run={run} onChange={(id) => setParams({ run: id }, { replace: true })} />
      </div>
      <div className="stack">
        <Card>
          <div className="flex flex-wrap items-end gap-4">
            <label>
              <span className="label block">Your reviewer code, not your name</span>
              <input value={reviewer} placeholder="voix1" autoComplete="off" spellCheck="false" maxLength={20}
                onChange={(e) => {
                  const code = e.target.value.trim().toLowerCase();
                  setReviewer(code);
                  setMessage(null);
                  try { localStorage.reviewer = code; } catch { /* Storage is blocked: type it again next time. */ }
                }} />
            </label>
            <label className="min-w-0">
              <span className="label block">Answer</span>
              <select value={index} onChange={(e) => open(Number(e.target.value))}>
                {answers.map((p, i) => (
                  <option key={keyOf(p)} value={i}>
                    {[saved[keyOf(p)] && "✓", p.asr_source?.case_id ?? p.case_id, cases[p.case_id]?.title, methodLabel(p.retrieval_method)].filter(Boolean).join(" · ")}
                  </option>
                ))}
              </select>
            </label>
            <p className="label">{answers.filter((p) => saved[keyOf(p)]).length} of {answers.length} rated by you</p>
          </div>
          {wanted && found < 0 && <p role="alert" className="note mt-4">The requested answer cannot be rated. This is another one.</p>}
        </Card>

        <div className="pair">
          <div className="stack content-start">
            <Card>
              <CardHeader title="Question" action={<span className="label">{methodLabel(answer.retrieval_method)}, {answer.branch === "exact_text" ? "written" : "spoken"}</span>} />
              <p className="quote">{queryOf(answer, cases, transcripts) ?? "Not available"}</p>
              {answer.branch !== "exact_text" && (
                <><p className="label mt-4">What the person said</p><p>{question?.query_reference ?? "Not available"}</p></>
              )}
              <p className="label mt-5">Generated answer</p>
              <AnswerText prediction={answer} />
              <p className="label mt-5">Expected</p>
              <p className="quote">{question?.expected_answer ?? "No fixed answer"}</p>
              <p className="label mt-2">{ACTIONS[question?.expected_action] ?? "Not available"}</p>
            </Card>
            <Card>
              <h2 className="mb-3">Cited passages</h2>
              <PassageList key={`cited-${key}`} items={ranked(cited)} passages={passages} expected={question?.gold_passage_ids} open />
              <h3 className="mt-6 mb-3">Right passages</h3>
              <PassageList key={`right-${key}`} items={ranked(question?.gold_passage_ids ?? [])} passages={passages} cited={cited} />
            </Card>
          </div>

          <Card className="self-start">
            <CardHeader title="Evaluation" action={<span className="label">0 no, 1 partly, 2 yes</span>} />
            <fieldset disabled={!ready}>
              {CRITERIA.map(([name, label, help]) => (
                <div key={name} className="criterion">
                  <div><h3>{label}</h3><p className="label">{help}</p></div>
                  <Segmented label={label} options={[0, 1, 2]} value={draft.criteria[name]}
                    onChange={(score) => edit({ criteria: { ...draft.criteria, [name]: score } })} />
                </div>
              ))}
              <label htmlFor="reason" className="mt-3 mb-2 block font-bold">Reason</label>
              <textarea id="reason" maxLength={2000} value={draft.rationale} onChange={(e) => edit({ rationale: e.target.value })} />
            </fieldset>
            <div className="mt-5 flex flex-wrap items-center gap-4">
              <Button onClick={save} disabled={!ready || !complete || !changed}>Save review</Button>
              <Button variant="secondary" onClick={next}>Next case</Button>
              <p role="status" className={shownMessage?.failed ? "text-spoken-text" : "label"}>{shownMessage?.text ?? hint}</p>
            </div>
          </Card>
        </div>
        <Sources run={run} />
      </div>
    </>
  );
}
