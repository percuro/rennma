import type { Plan } from '../lib/types';
import { useT } from '../i18n';

/** Where the season stands, in words: "Woche 4 von 20 · Aufbau"; without a race the focus stands for the phase */
export function useSeasonWords(plan: Plan | undefined, start?: string): string | null {
  const t = useT();
  const weeks = plan?.season?.weeks ?? [];
  const index = weeks.findIndex((week) => week.start === (start ?? weeks[(plan?.season?.current ?? 0) - 1]?.start));
  if (index < 0) return null;
  const { phase, focus, recovery, race, side_race } = weeks[index];
  return [
    t.plan.week(index + 1, weeks.length),
    focus ? t.plan.focuses[focus].name : t.plan.phases[phase],
    recovery && t.plan.recoveryWeek,
    race ? t.plan.raceWeek : side_race && t.plan.sideRace,
  ].filter(Boolean).join(' · ');
}
