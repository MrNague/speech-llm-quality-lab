/** One retrieved passage. A missing score is shown as "Not available", never as 0. */
export function PassageRow({ rank, source, score, children }) {
  return (
    <div className="passage">
      <span className="mono">{String(rank).padStart(2, "0")}</span>
      <div>
        <p className="label">{source}</p>
        <p>{children}</p>
      </div>
      <span className="mono">{score ?? "Not available"}</span>
    </div>
  );
}
