import type { ReactNode } from 'react';
import type { Night } from '../../lib/types';
import { hours } from '../../lib/training';
import { useFormat } from '../../hooks/useFormat';
import { useT } from '../../i18n';

export interface Reading {
  label: string;
  /** null = Garmin has none: named, never 0 */
  value: string | null;
  sub?: string | null;
}

/** Small values side by side, each with what is usual for this person. */
export function Readings({ label, readings }: { label: string; readings: Reading[] }) {
  const none = useT().recovery.noData;
  return (
    <dl className="stats compact" aria-label={label}>
      {readings.map((one): ReactNode => (
        <div key={one.label} className="stat">
          <dt className="label">{one.label}</dt>
          <dd className="value">{one.value ?? <span className="none">{none}</span>}</dd>
          {one.sub && <dd className="sub">{one.sub}</dd>}
        </div>
      ))}
    </dl>
  );
}

/** What the watch measured last night. Body Battery stands there to look at and decides nothing. */
export function NightReadings({ night }: { night: Night }) {
  const t = useT();
  const f = useFormat();
  const b = t.balance;
  const { usual_sleep: sleep, usual_heart_rate: beats, hrv_week: week, hrv_low: low, hrv_high: high } = night;
  if ([night.sleep_seconds, night.hrv, night.resting_heart_rate, night.battery].every((value) => value === null)) return <p className="subtle">{b.nightNone}</p>;
  const readings: Reading[] = [
    {
      label: b.values.sleep,
      value: night.sleep_seconds === null ? null : `${hours(night.sleep_seconds)} h`,
      sub: sleep === null || night.sleep_seconds === null ? null : (night.sleep_short ? b.short : b.usual)(`${hours(sleep)} h`),
    },
    {
      label: b.values.hrv,
      value: night.hrv === null ? null : `${f.number(night.hrv)} ms`,
      sub: week === null || low === null || high === null ? null : b.hrvWeek(Math.round(week), Math.round(low), Math.round(high)),
    },
    {
      label: b.values.heartRate,
      value: night.resting_heart_rate === null ? null : f.number(night.resting_heart_rate),
      sub: beats === null || night.resting_heart_rate === null ? null : (night.heart_rate_high ? b.raised : b.usual)(f.number(Math.round(beats))),
    },
    { label: b.values.battery, value: night.battery === null ? null : f.number(night.battery), sub: night.battery === null ? null : b.batteryHighest },
  ];
  return (
    <>
      <Readings label={b.night} readings={readings} />
      {night.cycle && <p className="subtle small">{night.cycle === 'by_half' ? b.byHalf : b.doubtful}</p>}
    </>
  );
}
