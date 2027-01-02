import { diffWords } from "diff";
import { Mark } from "./ui/Mark";

/** The reference and the transcript in one line: what was said in blue, what was heard in orange. */
export function DiffText({ reference, prediction }) {
  return (
    <p className="quote">
      {diffWords(reference, prediction).map((part, i) => {
        if (!part.added && !part.removed) return <span key={i}>{part.value}</span>;
        return <span key={i}><Mark tone={part.removed ? "written" : "spoken"}>{part.value.trim()}</Mark> </span>;
      })}
    </p>
  );
}
