import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query';
import { useI18n } from '../i18n';
import { apiFetch } from '../lib/api';
import type { Activity, Balance } from '../lib/types';
import { TRAINING_KEY } from './useTraining';

export const BALANCE_KEY = [...TRAINING_KEY, 'balance'] as const;

/** The balance of today, morning or evening, whichever it is on the server. */
export function useBalance() {
  const { lang } = useI18n();
  return useQuery({ queryKey: [...BALANCE_KEY, lang], queryFn: () => apiFetch<Balance>(`/v1/balance?lang=${lang}`), staleTime: 60_000 });
}

/** Plan, recovery and history rest on the same answers; the balance itself is already the new one. */
const refreshOthers = (queryClient: QueryClient) =>
  queryClient.invalidateQueries({ queryKey: TRAINING_KEY, predicate: (query) => query.queryKey[1] !== 'balance' });

export interface BalanceChange {
  /** Below /v1/balance: "feeling", "sessions/12", "entries/3/pain", "challenge/done" */
  path: string;
  method: 'PUT' | 'POST' | 'DELETE';
  body?: object;
}

/** Whatever is answered or tapped: the server answers with the whole balance. */
export function useChangeBalance() {
  const { lang } = useI18n();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ path, method, body }: BalanceChange) =>
      apiFetch<Balance>(`/v1/balance/${path}?lang=${lang}`, { method, body: body && JSON.stringify(body) }),
    onSuccess: (balance) => {
      queryClient.setQueryData([...BALANCE_KEY, lang], balance);
      return refreshOthers(queryClient);
    },
  });
}

/** How hard a session felt, 0 to 10; null takes it back. */
export function useRate(id: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (exertion: number | null) =>
      apiFetch<Activity>(`/v1/activities/${id}/exertion`, { method: 'PUT', body: JSON.stringify({ exertion }) }),
    // It counts for the days after it, so the whole training is asked for again
    onSuccess: () => queryClient.invalidateQueries({ queryKey: TRAINING_KEY }),
  });
}
