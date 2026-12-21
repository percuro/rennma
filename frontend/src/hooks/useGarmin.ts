import { useEffect, useRef } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch } from '../lib/api';
import type { Garmin } from '../lib/types';
import { TRAINING_KEY } from './useTraining';

export const GARMIN_KEY = ['garmin'] as const;

/** The person's Garmin connection; asked every few seconds while something is coming in. */
export function useGarmin() {
  return useQuery({
    queryKey: GARMIN_KEY,
    queryFn: () => apiFetch<Garmin>('/v1/garmin'),
    staleTime: 30_000,
    refetchInterval: (query) => (query.state.data?.busy ? 2_000 : 5 * 60_000),
  });
}

export function useSyncNow() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => apiFetch<Garmin>('/v1/garmin/sync', { method: 'POST' }),
    onSuccess: (state) => queryClient.setQueryData(GARMIN_KEY, state),
  });
}

/** Reads what is on the page again when a sync brought something (used once, in the app's frame). */
export function useFreshTraining() {
  const queryClient = useQueryClient();
  const { data } = useGarmin();
  const stamp = data && `${data.last_sync_at}|${data.activities}`;
  const seen = useRef<string | undefined>(undefined);
  useEffect(() => {
    if (stamp === undefined) return;
    if (seen.current !== undefined && seen.current !== stamp) void queryClient.invalidateQueries({ queryKey: TRAINING_KEY });
    seen.current = stamp;
  }, [stamp, queryClient]);
}
