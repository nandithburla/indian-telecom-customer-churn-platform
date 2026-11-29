// Loads data from the API and tracks loading / error state.
// Usage: const { data, loading, error, reload } = useApi(api.overview);
import { useCallback, useEffect, useState } from "react";

export function useApi(loader, deps = []) {
  const [state, setState] = useState({ data: null, loading: true, error: "" });

  const reload = useCallback(() => {
    setState((s) => ({ ...s, loading: true, error: "" }));
    loader()
      .then((data) => setState({ data, loading: false, error: "" }))
      .catch((e) => setState({ data: null, loading: false, error: e.message }));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  useEffect(() => { reload(); }, [reload]);
  return { ...state, reload };
}
