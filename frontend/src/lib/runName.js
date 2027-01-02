const date = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short" });

export function runName(run) {
  if (run.fictional) return "Sample";
  const passages = run.config?.passages_per_question;
  return [date.format(new Date(run.started_at)), run.kind === "experiment" ? "typed and spoken" : "typed only",
    passages && `${passages} passages`].filter(Boolean).join(" · ");
}
