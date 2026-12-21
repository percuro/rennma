/** Times, distances and speeds of a session in words; what a sport is measured in. */

import type { Format } from './format';
import type { ActivityRow, SportGroup } from './types';
import type { Messages } from '../i18n';

const pad = (value: number) => String(value).padStart(2, '0');

/** Hours and minutes, for sums: 19200 → "5:20" */
export function hours(seconds: number): string {
  const minutes = Math.round(seconds / 60);
  return `${Math.floor(minutes / 60)}:${pad(minutes % 60)}`;
}

/** A session to the second: "40:00", "1:30:05" */
export function duration(seconds: number): string {
  const [h, m, s] = [Math.floor(seconds / 3600), Math.floor((seconds % 3600) / 60), seconds % 60];
  return h > 0 ? `${h}:${pad(m)}:${pad(s)}` : `${m}:${pad(s)}`;
}

/** "7,10 km", in the water and below a kilometre "800 m" */
export function distance(meters: number, group: SportGroup, f: Format): string {
  if (group === 'swim' || meters < 1000) return `${f.number(Math.round(meters))} m`;
  return `${f.decimal(meters / 1000, meters < 100_000 ? 1 : 0)} km`;
}

export interface Speed {
  label: 'pace' | 'speed';
  value: string;
}

/** How fast: minutes a kilometre on foot, minutes per 100 m in the water, km/h on the bike and otherwise. */
export function speed(activity: Pick<ActivityRow, 'group' | 'type_key' | 'seconds' | 'meters'> & { moving_seconds: number | null }, f: Format): Speed | null {
  const seconds = activity.moving_seconds ?? activity.seconds;
  if (!activity.meters || seconds <= 0) return null;
  const perKm = seconds / (activity.meters / 1000);
  if (activity.group === 'swim') return { label: 'pace', value: `${duration(Math.round(perKm / 10))} /100 m` };
  // Cross-country skiing wears the colour of running, but nobody counts its minutes a kilometre
  if (activity.group === 'run' && !activity.type_key.includes('skiing')) return { label: 'pace', value: `${duration(Math.round(perKm))} /km` };
  return { label: 'speed', value: `${f.decimal(3600 / perKm, 1)} km/h` };
}

/** "Rad indoor"; a kind the app has no word for is called like its group. */
export function kindName(activity: Pick<ActivityRow, 'type_key' | 'group'>, t: Messages): string {
  return t.sports.kinds[activity.type_key] ?? t.sports.groups[activity.group];
}
