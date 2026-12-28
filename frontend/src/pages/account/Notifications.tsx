import { useFeedback } from '../../components/feedback-context';
import { queryState } from '../../components/queryState';
import { useFormat } from '../../hooks/useFormat';
import {
  useChoosePush, usePushConfig, usePushDevices, usePushTimes, useRemovePushDevice, useSetPushTimes, useTestPush, useThisDevice,
} from '../../hooks/useNotifications';
import { useT } from '../../i18n';
import { errorText } from '../../lib/api';
import { PermissionDeniedError, currentPushState, type PushChoice } from '../../lib/push';
import type { PushTimes } from '../../lib/types';

/** Every half hour from one to the other; a time in between (set by an app) is kept in its place. */
function halfHours(first: string, last: string, now: string): string[] {
  const minutes = (time: string) => Number(time.slice(0, 2)) * 60 + Number(time.slice(3, 5));
  const times = [];
  for (let at = minutes(first); at <= minutes(last); at += 30) {
    times.push(`${String(Math.floor(at / 60)).padStart(2, '0')}:${String(at % 60).padStart(2, '0')}`);
  }
  return times.includes(now) ? times : [...times, now].sort();
}

/** Morning and evening on this device, when they come, and the other devices that get them. */
export function Notifications() {
  const n = useT().notifications;
  const config = usePushConfig();
  const here = useThisDevice(config.data?.enabled === true);
  const times = usePushTimes();
  if (!config.data || !times.data) return queryState([config, times], false);
  if (!config.data.enabled) return <p className="subtle">{n.offHere}</p>;
  return (
    <>
      <ThisDevice publicKey={config.data.public_key ?? ''} here={here} times={times.data} />
      <Times times={times.data} />
      <OtherDevices id={here.data?.id} />
    </>
  );
}

interface ThisDeviceProps {
  publicKey: string;
  here: ReturnType<typeof useThisDevice>;
  times: PushTimes;
}

function ThisDevice({ publicKey, here, times }: ThisDeviceProps) {
  const n = useT().notifications;
  const { toast } = useFeedback();
  const choose = useChoosePush(publicKey);
  const test = useTestPush();
  const state = currentPushState();
  if (state !== 'ready') return <p className="notice">{n.not[state]}</p>;
  const device = here.data ?? null;
  const now: PushChoice = { morning: device?.morning ?? false, evening: device?.evening ?? false };
  const set = (change: Partial<PushChoice>) => choose.mutate({ here: device, want: { ...now, ...change } });
  const busy = here.isPending || choose.isPending;
  const failed = choose.error ?? test.error ?? here.error;
  return (
    <fieldset className="plain">
      <legend>{n.thisDevice}</legend>
      <label className="check">
        <input type="checkbox" checked={now.morning} disabled={busy} onChange={(e) => set({ morning: e.target.checked })} />
        <span>{n.morning}<span className="subtle small"> · {n.morningWhen(times.morning_latest.slice(0, 5))}</span></span>
      </label>
      <label className="check">
        <input type="checkbox" checked={now.evening} disabled={busy} onChange={(e) => set({ evening: e.target.checked })} />
        <span>{n.evening}<span className="subtle small"> · {n.eveningWhen(times.evening_at.slice(0, 5))}</span></span>
      </label>
      {failed && <p className="error" role="alert">{failed instanceof PermissionDeniedError ? n.notAllowed : errorText(failed)}</p>}
      {device && (
        <button type="button" className="button small" disabled={busy || test.isPending} onClick={() => test.mutate(device.id, { onSuccess: () => toast(n.tested) })}>{n.test}</button>
      )}
    </fieldset>
  );
}

function Times({ times }: { times: PushTimes }) {
  const n = useT().notifications;
  const save = useSetPushTimes();
  const choice = (name: keyof PushTimes, label: string, first: string, last: string) => {
    const now = times[name].slice(0, 5);
    return (
      <label className="field">
        <span>{label}</span>
        <select value={now} disabled={save.isPending} onChange={(e) => save.mutate({ ...times, [name]: e.target.value })}>
          {halfHours(first, last, now).map((time) => <option key={time} value={time}>{time}</option>)}
        </select>
      </label>
    );
  };
  return (
    <div className="aside">
      <h3>{n.times}</h3>
      <div className="grid-2">
        {choice('morning_latest', n.morningLatest, '05:30', '12:00')}
        {choice('evening_at', n.eveningAt, '18:00', '23:30')}
      </div>
      {save.isError && <p className="error" role="alert">{errorText(save.error)}</p>}
    </div>
  );
}

function OtherDevices({ id }: { id?: number }) {
  const t = useT();
  const n = t.notifications;
  const f = useFormat();
  const devices = usePushDevices();
  const remove = useRemovePushDevice();
  const others = devices.data?.filter((device) => device.id !== id) ?? [];
  if (others.length === 0) return null;
  return (
    <div className="aside">
      <h3>{n.others}</h3>
      <ul className="list">
        {others.map((device) => (
          <li key={device.id} className="row wrap">
            <span className="main">
              <span className="title">{device.device ?? t.account.unknownDevice}</span>
              <span className="meta">
                {[n.gets(device), device.last_error ? n.failed : device.last_success_at && n.lastSent(f.date(device.last_success_at))].filter(Boolean).join(' · ')}
              </span>
            </span>
            <button type="button" className="button small" disabled={remove.isPending} onClick={() => remove.mutate(device.id)}>{n.remove}</button>
          </li>
        ))}
      </ul>
      {remove.isError && <p className="error" role="alert">{errorText(remove.error)}</p>}
    </div>
  );
}
