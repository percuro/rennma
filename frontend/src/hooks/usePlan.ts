import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch } from '../lib/api';
import type { Plan, PlanSetup, SessionDetail } from '../lib/types';
import { useI18n } from '../i18n';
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

export function usePlanSetup() {
  return useQuery({ queryKey: SETUP_KEY, queryFn: () => apiFetch<PlanSetup>('/v1/plan/setup'), staleTime: STALE });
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
      return queryClient.invalidateQueries({ queryKey: PLAN_KEY });
    },
  });
}

export function useMakeWeek() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (start: string) => apiFetch<Plan>('/v1/plan/weeks', { method: 'POST', body: JSON.stringify({ start }) }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: PLAN_KEY }),
  });
}
