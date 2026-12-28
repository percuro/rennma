import { useInfiniteQuery } from '@tanstack/react-query';
import { apiFetch } from '../lib/api';
import type { ActivityPage } from '../lib/types';
import { STALE, TRAINING_KEY } from './useTraining';

/** Page by page. A file of its own: only the history needs the code for it, not the start of the app. */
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
