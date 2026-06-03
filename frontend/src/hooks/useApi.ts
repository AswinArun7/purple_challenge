import { useState, useEffect, useCallback } from 'react';
import type { ApiState } from '../types';

export function useApi<T>(
  fetchFn: () => Promise<{ data: T }>,
  deps: unknown[] = [],
  autoRefreshMs?: number
): ApiState<T> & { refetch: () => void } {
  const [state, setState] = useState<ApiState<T>>({
    data: null,
    loading: true,
    error: null,
  });

  const fetch = useCallback(async () => {
    setState(prev => ({ ...prev, loading: true, error: null }));
    try {
      const response = await fetchFn();
      setState({ data: response.data, loading: false, error: null });
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Failed to fetch data';
      setState(prev => ({ ...prev, loading: false, error: msg }));
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  useEffect(() => {
    fetch();
  }, [fetch]);

  useEffect(() => {
    if (!autoRefreshMs) return;
    const interval = setInterval(fetch, autoRefreshMs);
    return () => clearInterval(interval);
  }, [fetch, autoRefreshMs]);

  return { ...state, refetch: fetch };
}
