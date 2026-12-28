import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch } from '../lib/api';
import type { Dna, DnaSpan, Recovery } from '../lib/types';
import { BALANCE_KEY } from './useBalance';
import { TRAINING_KEY } from './useTraining';

export const RECOVERY_KEY = [...TRAINING_KEY, 'recovery'] as const;

export function useRecovery() {
  return useQuery({ queryKey: RECOVERY_KEY, queryFn: () => apiFetch<Recovery>('/v1/recovery'), staleTime: 60_000 });
}

/** Load and recovery of every day of the span. */
export function useDna(span: DnaSpan) {
  return useQuery({ queryKey: [...RECOVERY_KEY, 'dna', span], queryFn: () => apiFetch<Dna>(`/v1/recovery/dna?span=${span}`), staleTime: 60_000 });
}

/** How one feels today, 1 to 5; null takes it back. */
export function useFeeling() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (feeling: number | null) =>
      apiFetch<Recovery>('/v1/recovery/feeling', { method: 'PUT', body: JSON.stringify({ feeling }) }),
    onSuccess: (recovery) => {
      queryClient.setQueryData(RECOVERY_KEY, recovery);
      // The balance on the overview rests on the same answer
      return queryClient.invalidateQueries({ queryKey: BALANCE_KEY });
    },
  });
}
