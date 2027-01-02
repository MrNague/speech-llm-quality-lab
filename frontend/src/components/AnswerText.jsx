import { ACTIONS } from "../lib/answers";

/** The generated answer, or why there is none. */
export function AnswerText({ prediction }) {
  const output = prediction.parsed_output;
  if (prediction.status !== "success" || !output) {
    return <p className="note">No valid answer ({prediction.error_code ?? prediction.status})</p>;
  }
  return (
    <>
      <p className="quote">{output.text}</p>
      <p className="label mt-2">{ACTIONS[output.action] ?? output.action}</p>
    </>
  );
}
