import { diffWords } from "diff";
import { Mark } from "./ui/Mark";

/** Both texts in one line. Said but not heard: blue and struck through. Heard instead: orange. */
export function DiffText({ reference, prediction }) {
  return (
    <p className="quote">
      {diffWords(reference, prediction).map((part, i) => {
        if (!part.added && !part.removed) return <span key={i}>{part.value}</span>;
        return <span key={i}>
          <Mark tone={part.removed ? "written" : "spoken"}>
            <span className="sr-only">{part.removed ? "said: " : "heard: "}</span>
            {part.removed ? <del>{part.value.trim()}</del> : part.value.trim()}
          </Mark>{" "}
        </span>;
      })}
    </p>
  );
}
