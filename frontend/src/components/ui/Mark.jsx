/** A highlighted word. tone: "written" for the typed text, "spoken" for the transcript. */
export function Mark({ tone = "written", children }) {
  return <mark className={`mark mark-${tone}`}>{children}</mark>;
}
