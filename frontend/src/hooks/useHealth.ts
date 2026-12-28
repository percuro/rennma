import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch } from '../lib/api';
import type { EntryWrite, Health } from '../lib/types';
import { TRAINING_KEY } from './useTraining';

export const HEALTH_KEY = [...TRAINING_KEY, 'health'] as const;

/** Illness, injury and period as entered; only for the person themselves. */
export function useHealth(enabled = true) {
  return useQuery({ queryKey: HEALTH_KEY, queryFn: () => apiFetch<Health>('/v1/health-entries'), staleTime: 60_000, enabled });
}

export type HealthChange =
  | { what: 'save'; id?: number; entry: EntryWrite }
  | { what: 'delete'; id: number }
  | { what: 'cycle'; on: boolean };

function send(change: HealthChange) {
  switch (change.what) {
    case 'save':
      return apiFetch<Health>(`/v1/health-entries${change.id === undefined ? '' : `/${change.id}`}`, {
        method: change.id === undefined ? 'POST' : 'PUT',
        body: JSON.stringify(change.entry),
      });
    case 'delete':
      return apiFetch<Health>(`/v1/health-entries/${change.id}`, { method: 'DELETE' });
    case 'cycle':
      return apiFetch<Health>('/v1/health-entries/cycle', { method: 'PUT', body: JSON.stringify({ on: change.on }) });
  }
}

/** Balance, plan and recovery follow every entry. */
export function useChangeHealth() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: send,
    onSuccess: (health) => {
      queryClient.setQueryData(HEALTH_KEY, health);
      return queryClient.invalidateQueries({ queryKey: TRAINING_KEY, predicate: (query) => query.queryKey[1] !== 'health' });
    },
  });
}
