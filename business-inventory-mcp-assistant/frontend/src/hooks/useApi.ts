import { useCallback, useEffect, useState } from "react";

/** Load data whenever `deps` change; ignores responses that arrive late. */
export function useApi<T>(load: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [version, setVersion] = useState(0);
  const reload = useCallback(() => setVersion((v) => v + 1), []);
  useEffect(() => {
    let current = true;
    setLoading(true);
    setError("");
    load()
      .then((result) => current && setData(result))
      .catch((e: Error) => { if (current) { setData(null); setError(e.message); } })
      .finally(() => current && setLoading(false));
    return () => { current = false; };
  }, [...deps, version]);
  return { data, error, loading, reload };
}
