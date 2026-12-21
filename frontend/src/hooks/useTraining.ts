import { useInfiniteQuery, useQuery } from '@tanstack/react-query';
import { apiFetch } from '../lib/api';
import type { Activity, ActivityPage, History, Span, Today } from '../lib/types';

/** Everything that changes with a sync starts with this key. */
export const TRAINING_KEY = ['training'] as const;

const STALE = 60_000;

export function useToday() {
  return useQuery({ queryKey: [...TRAINING_KEY, 'today'], queryFn: () => apiFetch<Today>('/v1/today'), staleTime: STALE });
}

export function useHistory(span: Span) {
  return useQuery({
    queryKey: [...TRAINING_KEY, 'history', span],
    queryFn: () => apiFetch<History>(`/v1/history?span=${span}`),
    staleTime: STALE,
  });
}

export function useActivities() {
  return useInfiniteQuery({
    queryKey: [...TRAINING_KEY, 'activities'],
    queryFn: ({ pageParam }) =>
      apiFetch<ActivityPage>(`/v1/activities${pageParam ? `?before=${encodeURIComponent(pageParam)}` : ''}`),
    initialPageParam: null as string | null,
    getNextPageParam: (page) => page.next_before,
    staleTime: STALE,
  });
}

export function useActivity(id: number) {
  return useQuery({
    queryKey: [...TRAINING_KEY, 'activity', id],
    queryFn: () => apiFetch<Activity>(`/v1/activities/${id}`),
    staleTime: STALE,
  });
}
