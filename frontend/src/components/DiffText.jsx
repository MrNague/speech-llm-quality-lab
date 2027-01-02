import { diffWords } from "diff";
import { Mark } from "./ui/Mark";

/**
 * Both texts in one line. Said but not heard: blue and struck through. Heard instead: orange.
 * With side="written" or side="spoken": only that text, with its different words marked.
 */
export function DiffText({ reference, prediction, side }) {
  const parts = diffWords(reference, prediction).filter((part) => !side || !(side === "written" ? part.added : part.removed));
  return (
    <p className="quote">
      {parts.map((part, i) => {
        if (!part.added && !part.removed) return <span key={i}>{part.value}</span>;
        const text = part.value.trim();
        return <span key={i}>
          <Mark tone={part.removed ? "written" : "spoken"}>
            {!side && <span className="sr-only">{part.removed ? "said: " : "heard: "}</span>}
            {part.removed && !side ? <del>{text}</del> : text}
          </Mark>{" "}
        </span>;
      })}
    </p>
  );
}
