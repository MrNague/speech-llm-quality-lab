const date = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short" });

export function runName(run) {
  if (run.fictional) return "Sample";
  if (run.kind === "damaged") return `${date.format(new Date(run.started_at))} · cannot be read`;
  if (run.kind === "transcripts") return [date.format(new Date(run.started_at)), run.model_id.split("/").pop(), run.status !== "completed" && run.status].filter(Boolean).join(" · ");
  const passages = run.config?.passages_per_question;
  return [date.format(new Date(run.started_at)), run.kind === "experiment" ? "typed and spoken" : "typed only",
    passages && `${passages} passages`].filter(Boolean).join(" · ");
}
