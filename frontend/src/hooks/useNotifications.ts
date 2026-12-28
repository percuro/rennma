import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch } from '../lib/api';
import { enablePush, forgetLocalSubscription, thisDevice, type PushChoice } from '../lib/push';
import type { PushDevice, PushTimes } from '../lib/types';

const CONFIG_KEY = ['push', 'config'] as const;
const HERE_KEY = ['push', 'here'] as const;
const DEVICES_KEY = ['push', 'devices'] as const;
const TIMES_KEY = ['push', 'times'] as const;

/** Whether this server sends any, and the key a browser subscribes with. */
export function usePushConfig() {
  return useQuery({
    queryKey: CONFIG_KEY,
    queryFn: () => apiFetch<{ enabled: boolean; public_key: string | null }>('/v1/push/config'),
    staleTime: Infinity,
  });
}

/** What this device gets, null for nothing. */
export function useThisDevice(enabled: boolean) {
  return useQuery({ queryKey: HERE_KEY, queryFn: thisDevice, enabled, staleTime: 60_000 });
}

export function usePushDevices() {
  return useQuery({ queryKey: DEVICES_KEY, queryFn: () => apiFetch<PushDevice[]>('/v1/push/subscriptions') });
}

export function usePushTimes() {
  return useQuery({ queryKey: TIMES_KEY, queryFn: () => apiFetch<PushTimes>('/v1/push/times') });
}

export function useSetPushTimes() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (times: PushTimes) => apiFetch<PushTimes>('/v1/push/times', { method: 'PUT', body: JSON.stringify(times) }),
    onSuccess: (times) => queryClient.setQueryData(TIMES_KEY, times),
  });
}

const remove = (id: number) => apiFetch<void>(`/v1/push/subscriptions/${id}`, { method: 'DELETE' });

/** Morning and evening on this device: the first one turned on subscribes it, the last one turned off removes it. */
export function useChoosePush(publicKey: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ here, want }: { here: PushDevice | null; want: PushChoice }): Promise<PushDevice | null> => {
      if (want.morning || want.evening) {
        // Also when it is on already: this heals a subscription the browser has lost meanwhile
        return enablePush(publicKey, want);
      }
      if (here) await remove(here.id);
      await forgetLocalSubscription();
      return null;
    },
    onSuccess: (device) => {
      queryClient.setQueryData(HERE_KEY, device);
      return queryClient.invalidateQueries({ queryKey: DEVICES_KEY });
    },
  });
}

export function useRemovePushDevice() {
  const queryClient = useQueryClient();
  return useMutation({ mutationFn: remove, onSettled: () => queryClient.invalidateQueries({ queryKey: DEVICES_KEY }) });
}

export function useTestPush() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => apiFetch<void>(`/v1/push/subscriptions/${id}/test`, { method: 'POST' }),
    // A device that is gone was removed by it
    onError: () => queryClient.invalidateQueries({ queryKey: ['push'] }),
  });
}
