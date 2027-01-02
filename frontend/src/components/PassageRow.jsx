/** One retrieved passage. A missing score is shown as "Not available", never as 0. Without a rank: the search did not find it. */
export function PassageRow({ rank, source, score, children }) {
  return (
    <div className="passage">
      <span className="mono">{rank ? String(rank).padStart(2, "0") : "–"}</span>
      <div>
        <p className="label">{source}</p>
        <div>{children}</div>
      </div>
      <span className="mono">{score ?? "Not available"}</span>
    </div>
  );
}
