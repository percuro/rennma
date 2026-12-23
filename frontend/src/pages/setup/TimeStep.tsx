import { weekdayDate } from '../../lib/dates';
import { useFormat } from '../../hooks/useFormat';
import { useT } from '../../i18n';
import { Choice } from './Choice';
import type { StepProps } from './Step';

const WEEK = [0, 1, 2, 3, 4, 5, 6];

/** How many hours, and on which days. */
export function TimeStep({ setup, draft, setDraft }: StepProps) {
  const f = useFormat();
  const s = useT().plan.setup;
  const { time } = draft;
  const change = (values: Partial<typeof time>) => setDraft({ ...draft, time: { ...time, ...values } });
  // The field takes half hours
  const lately = setup.hours_lately === null ? null : Math.min(30, Math.max(1, Math.round(setup.hours_lately * 2) / 2));
  return (
    <>
      <div className="grid-2 bottom">
        <label className="field">
          <span>{s.hoursNow}</span>
          <input type="number" inputMode="decimal" required min={1} max={30} step={0.5} value={time.hours_now} onChange={(e) => change({ hours_now: e.target.value })} />
        </label>
        <label className="field">
          <span>{s.hoursPeak}</span>
          <input type="number" inputMode="decimal" required min={1} max={30} step={0.5} value={time.hours_peak} onChange={(e) => change({ hours_peak: e.target.value })} />
        </label>
      </div>
      {lately !== null && Number(time.hours_now) !== lately && (
        <p className="lately">
          <span>{s.lately(f.decimal(setup.hours_lately!, 1))}</span>
          <button type="button" className="button small" onClick={() => change({ hours_now: String(lately), hours_peak: String(Math.max(lately, Number(time.hours_peak) || 0)) })}>{s.takeLately}</button>
        </p>
      )}
      <p className="hint m-0">{s.hoursHint}</p>
      <Choice label={s.days} week>
        {WEEK.map((day) => {
          const on = time.days.includes(day);
          const days = on ? time.days.filter((other) => other !== day) : [...time.days, day].sort();
          return (
            <DayChip key={day} day={day} on={on} onClick={() => change({ days, long_day: days.includes(time.long_day) ? time.long_day : (days.at(-1) ?? time.long_day) })} />
          );
        })}
      </Choice>
      <Choice label={s.longDay} week>
        {time.days.map((day) => <DayChip key={day} day={day} on={time.long_day === day} onClick={() => change({ long_day: day })} />)}
      </Choice>
    </>
  );
}

function DayChip({ day, on, onClick }: { day: number; on: boolean; onClick: () => void }) {
  const f = useFormat();
  const iso = weekdayDate(day);
  return <button type="button" className="chip" aria-pressed={on} onClick={onClick}>{f.weekday(iso)}<span className="sr-only">, {f.long(iso).split(/[, ]/)[0]}</span></button>;
}
