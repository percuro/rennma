import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch } from '../lib/api';
import type { Focus, Plan, PlanSetup, Review, SessionDetail } from '../lib/types';
import { useI18n } from '../i18n';
import { BALANCE_KEY } from './useBalance';
import { TRAINING_KEY } from './useTraining';

// Below the key of the training: a sync can tick off a session
export const PLAN_KEY = [...TRAINING_KEY, 'plan'] as const;
export const SETUP_KEY = [...PLAN_KEY, 'setup'] as const;

const STALE = 60_000;

/** The week that begins on `start`; without it the running one. */
export function usePlan(start?: string) {
  return useQuery({
    queryKey: [...PLAN_KEY, 'week', start ?? 'now'],
    queryFn: () => apiFetch<Plan>(`/v1/plan${start ? `?week=${start}` : ''}`),
    staleTime: STALE,
  });
}

/** What was planned and done in the week that begins on `start`; without it the running one. */
export function useReview(start?: string) {
  return useQuery({
    queryKey: [...PLAN_KEY, 'review', start ?? 'now'],
    queryFn: () => apiFetch<Review>(`/v1/plan/review${start ? `?week=${start}` : ''}`),
    staleTime: STALE,
  });
}

export function usePlanSetup() {
  const { lang } = useI18n();
  return useQuery({ queryKey: [...SETUP_KEY, lang], queryFn: () => apiFetch<PlanSetup>(`/v1/plan/setup?lang=${lang}`), staleTime: STALE });
}

export interface BlockChoice {
  sport: string;
  focus: Focus;
  /** null = until further notice */
  weeks: number | null;
  start: 'this_week' | 'next_week';
}

/** What a plan is made from. Whatever is written, the week is made anew from today on. */
export type SetupChange =
  | { what: 'profile'; data: object }
  | { what: 'goal'; data: { sport: string; format: string; day: string; name: string } }
  | { what: 'block'; data: BlockChoice }
  | { what: 'race'; id?: number; data: { sport: string; format: string; day: string; name: string; minutes: number | null } }
  | { what: 'remove'; path: 'goal' | 'block' | `races/${number}` };

/** Several at once are written one after the other; the first that fails stops the rest. */
export function useChangeSetup() {
  const { lang } = useI18n();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (changes: SetupChange[]) => {
      for (const change of changes) {
        if (change.what === 'remove') {
          await apiFetch<void>(`/v1/plan/${change.path}`, { method: 'DELETE' });
          continue;
        }
        const id = change.what === 'race' ? change.id : undefined;
        const path = change.what === 'race' ? `races${id === undefined ? '' : `/${id}`}` : change.what;
        const setup = await apiFetch<PlanSetup>(`/v1/plan/${path}?lang=${lang}`, {
          method: change.what === 'race' && id === undefined ? 'POST' : 'PUT',
          body: JSON.stringify(change.data),
        });
        queryClient.setQueryData([...SETUP_KEY, lang], setup);
      }
    },
    // Also after a failure: what came before it is saved
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: BALANCE_KEY });
      return queryClient.invalidateQueries({ queryKey: PLAN_KEY });
    },
  });
}

export function usePlannedSession(id: number) {
  const { lang } = useI18n();
  return useQuery({
    queryKey: [...PLAN_KEY, 'session', id, lang],
    queryFn: () => apiFetch<SessionDetail>(`/v1/plan/sessions/${id}?lang=${lang}`),
    staleTime: STALE,
  });
}

/** Move, skip, tick off, or take one of these back. */
export function useChangeSession(id: number) {
  const { lang } = useI18n();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (change: { day?: string; state?: 'planned' | 'skipped' | 'done' }) =>
      apiFetch<SessionDetail>(`/v1/plan/sessions/${id}?lang=${lang}`, { method: 'PATCH', body: JSON.stringify(change) }),
    onSuccess: (session) => {
      queryClient.setQueryData([...PLAN_KEY, 'session', id, lang], session);
      void queryClient.invalidateQueries({ queryKey: BALANCE_KEY });
      return queryClient.invalidateQueries({ queryKey: PLAN_KEY });
    },
  });
}

/** After some time without training: go on as planned, or count the weeks anew from this one on. */
export function useAnswerPause() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (answer: { last: string; restart: boolean }) => apiFetch<Plan>('/v1/plan/pause', { method: 'POST', body: JSON.stringify(answer) }),
    // Also after a failure: another device may have answered already
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: BALANCE_KEY });
      return queryClient.invalidateQueries({ queryKey: PLAN_KEY });
    },
  });
}

export function useMakeWeek() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (start: string) => apiFetch<Plan>('/v1/plan/weeks', { method: 'POST', body: JSON.stringify({ start }) }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: BALANCE_KEY });
      return queryClient.invalidateQueries({ queryKey: PLAN_KEY });
    },
  });
}
