import { PassageRow } from "./PassageRow";
import { Badge } from "./ui/Badge";

/** Passages by id. `items` are { passage_id, rank, score }. Without a rank: not found by the search. Closed passages open with a click or Enter. */
export function PassageList({ items, passages, cited = [], expected = [], open = false }) {
  if (!items.length) return <p className="label">No passage</p>;
  return items.map(({ passage_id: id, rank, score }) => {
    const passage = passages[id];
    return (
      <PassageRow key={id} rank={rank} source={`${passage?.title ?? "Unknown passage"} · ${id}`} score={rank ? score?.toFixed(3) : "Not found"}>
        <details open={open}>
          <summary>
            {passage?.section || passage?.title || id}{" "}
            {cited.includes(id) && <Badge variant="info">Cited</Badge>}{" "}
            {expected.includes(id) && <Badge variant="success">Right passage</Badge>}
          </summary>
          <p className="mt-2 whitespace-pre-line">{passage?.text ?? "Not available"}</p>
          {passage?.source_url && <a className="underline" href={passage.source_url}>Open the guide</a>}
        </details>
      </PassageRow>
    );
  });
}
