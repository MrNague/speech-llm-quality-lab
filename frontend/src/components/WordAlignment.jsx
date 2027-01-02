import { Mark } from "./ui/Mark";

/** Each word that was said, above the word that was heard. `pairs` are [said, heard]; null: nothing. */
export function WordAlignment({ pairs }) {
  return (
    <div className="alignment">
      {pairs.map(([said, heard], i) => (
        <span key={i}>
          {said === heard ? <><span>{said}</span><span aria-hidden="true">{heard}</span></> : (
            <>
              <Mark><span className="sr-only">said: </span>{said ?? "–"}</Mark>
              <Mark tone="spoken"><span className="sr-only">heard: </span>{heard ?? "–"}</Mark>
            </>
          )}
        </span>
      ))}
    </div>
  );
}

export function ErrorKinds({ pairs }) {
  const count = (test) => pairs.filter(([said, heard]) => said !== heard && test(said, heard)).length;
  const kinds = [
    ["↔ Substitution", count((said, heard) => said !== null && heard !== null)],
    ["+ Insertion", count((said) => said === null)],
    ["− Deletion", count((said, heard) => heard === null)],
  ];
  return (
    <div className="kinds">
      {kinds.map(([name, number]) => (
        <span key={name} className={number ? "font-bold text-spoken-text" : ""}>{name}: {number}</span>
      ))}
    </div>
  );
}
