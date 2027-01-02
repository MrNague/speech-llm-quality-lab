import { Card } from "./ui/Card";

/** Instead of the page, while its data is loading or when the API has a problem. */
export function Status({ title, loading, error, children }) {
  return (
    <>
      <div className="page-head"><h1>{title}</h1></div>
      <Card>
        {error ? <p role="alert">{error}</p> : <p role="status">{loading ? "Loading…" : children}</p>}
      </Card>
    </>
  );
}
