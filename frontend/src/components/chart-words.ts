import { hours } from '../lib/training';
import type { Bucket } from '../lib/types';
import type { Messages } from '../i18n';

/** "Schwimmen 0:45, Kraft 0:20", "nichts" */
export function partsInWords(parts: Bucket['parts'], t: Messages): string {
  if (parts.length === 0) return t.chart.nothing;
  return parts.map((part) => `${t.sports.groups[part.group]} ${t.chart.hours(hours(part.seconds))}`).join(', ');
}
