import { useEffect, useState } from "react";

export const API = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";

async function request(path, options) {
  let response;
  try {
    response = await fetch(API + path, options);
  } catch {
    throw new Error("The API does not answer. Start it in the root folder: python -m backend");
  }
  const body = await response.json().catch(() => null);
  if (response.ok) return body;
  const detail = body?.detail;
  throw new Error(typeof detail === "string" ? detail : detail?.[0]?.msg ?? `Error ${response.status}`);
}

/** Read one address. `path` can be null: nothing to read yet. */
export function useApi(path) {
  const [result, setResult] = useState({});
  const [version, setVersion] = useState(0);

  useEffect(() => {
    if (!path) return;
    let current = true;
    request(path).then(
      (data) => current && setResult({ path, data }),
      (error) => current && setResult({ path, error: error.message }),
    );
    return () => { current = false; };
  }, [path, version]);

  const mine = path && result.path === path ? result : {};
  return {
    data: mine.data, error: mine.error, loading: Boolean(path) && mine.data === undefined && !mine.error,
    reload: () => { setResult({}); setVersion((v) => v + 1); },
  };
}

export const saveRating = (runId, rating) =>
  request(`/api/runs/${runId}/ratings`, {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(rating),
  });

export const audioUrl = (recordingId) => `${API}/api/recordings/${encodeURIComponent(recordingId)}/audio`;
