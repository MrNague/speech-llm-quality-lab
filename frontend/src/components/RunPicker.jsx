import { runName } from "../lib/runName";
import { SampleLabel } from "./ui/SampleLabel";

export function RunPicker({ runs, run, onChange }) {
  return (
    <div className="flex min-w-0 flex-wrap items-center gap-3">
      {run.fictional && <SampleLabel />}
      <select aria-label="Run" value={run.run_id} onChange={(e) => onChange(e.target.value)}>
        {runs.map((r) => <option key={r.run_id} value={r.run_id} disabled={r.kind === "damaged"}>{runName(r)}</option>)}
      </select>
    </div>
  );
}

/** Required by the license of the guides, and a notice when question text left this computer. */
export function Sources({ run }) {
  return (
    <p className="label">
      Passages: <a className="underline" href="https://www.service-public.gouv.fr">Service-Public.gouv.fr</a> / DILA, Licence Ouverte 2.0.
      {run.cost_status?.startsWith("external") && ` The question text and the passages were sent to an external LLM (${run.model_id}).`}
    </p>
  );
}
