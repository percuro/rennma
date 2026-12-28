import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query';
import { useI18n } from '../i18n';
import { apiFetch } from '../lib/api';
import { tracked, type Track } from '../lib/balance';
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
  /** Below /v1/balance: "feeling", "sessions/12", "entries/3/pain", "challenge" */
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

const TRACK_KEY = ['challenge-progress'] as const;

/**
 * A tap on the challenge of the day, many times a day and often on the way: to be seen at once, sent one after
 * the other. Neither plan nor history rest on it, so nothing else is asked for again.
 */
export function useTrackChallenge() {
  const { lang } = useI18n();
  const queryClient = useQueryClient();
  const key = [...BALANCE_KEY, lang];
  return useMutation({
    mutationKey: TRACK_KEY,
    scope: { id: TRACK_KEY[0] },
    mutationFn: (change: Track) =>
      apiFetch<Balance>(`/v1/balance/challenge/${'count' in change ? 'count' : 'done'}?lang=${lang}`, { method: 'PUT', body: JSON.stringify(change) }),
    onMutate: async (change) => {
      // An answer that is still on its way knows nothing of this tap
      await queryClient.cancelQueries({ queryKey: BALANCE_KEY });
      queryClient.setQueryData<Balance>(key, (balance) => balance && tracked(balance, change));
    },
    onSuccess: (balance) => {
      // With another tap waiting, this answer is already an old one
      if (queryClient.isMutating({ mutationKey: TRACK_KEY }) === 1) queryClient.setQueryData(key, balance);
    },
    onError: () => queryClient.invalidateQueries({ queryKey: BALANCE_KEY }),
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
