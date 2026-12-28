import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useI18n } from '../i18n';
import { apiFetch } from '../lib/api';
import type { Challenges, Topic } from '../lib/types';
import { BALANCE_KEY } from './useBalance';

export const CHALLENGES_KEY = ['challenges'] as const;

/** What the challenge of the day is drawn from: the ready ones, and one's own. */
export function useChallenges() {
  const { lang } = useI18n();
  return useQuery({ queryKey: [...CHALLENGES_KEY, lang], queryFn: () => apiFetch<Challenges>(`/v1/challenges?lang=${lang}`), staleTime: 60_000 });
}

export type ChallengesChange =
  | { what: 'switch'; key: string; on: boolean }
  | { what: 'add'; text: string; topic: Topic; times: number }
  | { what: 'remove'; id: number };

export function useChangeChallenges() {
  const { lang } = useI18n();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (change: ChallengesChange) => {
      switch (change.what) {
        case 'switch':
          return apiFetch<Challenges>(`/v1/challenges/ready/${change.key}?lang=${lang}`, { method: 'PUT', body: JSON.stringify({ on: change.on }) });
        case 'add':
          return apiFetch<Challenges>(`/v1/challenges/own?lang=${lang}`, { method: 'POST', body: JSON.stringify({ text: change.text, topic: change.topic, times: change.times }) });
        case 'remove':
          return apiFetch<Challenges>(`/v1/challenges/own/${change.id}?lang=${lang}`, { method: 'DELETE' });
      }
    },
    onSuccess: (challenges) => {
      queryClient.setQueryData([...CHALLENGES_KEY, lang], challenges);
      return queryClient.invalidateQueries({ queryKey: BALANCE_KEY });
    },
  });
}
