import { useState, type FormEvent } from 'react';
import type { Plan, PlanSetup, Race } from '../lib/types';
import { errorText } from '../lib/api';
import { addDays } from '../lib/dates';
import { pace, raceKind, readPace } from '../lib/plan';
import { hours } from '../lib/training';
import { useFormat } from '../hooks/useFormat';
import { useChangeSetup, usePlanSetup, type SetupChange } from '../hooks/usePlan';
import { useT } from '../i18n';
import { useFeedback } from './feedback-context';
import { FlagIcon, PlusIcon } from './Icons';
import { queryState } from './queryState';
import { RaceFields } from './RaceFields';
import { SettingRow } from './SettingRow';
import { Sheet } from './Sheet';

/** The races on the way: the training goes on, with a little room before and after each. */
export function Races({ plan }: { plan: Plan }) {
  const t = useT();
  const f = useFormat();
  const r = t.plan.races;
  // The race that is open; 'new' for one that is not there yet
  const [open, setOpen] = useState<Race | 'new' | null>(null);
  return (
    <section aria-labelledby="races">
      <div className="label-row">
        <h2 className="label" id="races">{r.title}</h2>
        <button type="button" className="button small" onClick={() => setOpen('new')}><PlusIcon />{r.add}</button>
      </div>
      {plan.races.length > 0 ? (
        <ul className="group">
          {plan.races.map((race) => (
            <SettingRow
              key={race.id}
              icon={<FlagIcon />}
              title={race.name}
              value={`${f.short(race.day)} · ${raceKind(race, t)}`}
              badge={<span className="tail">{r.left(race.days_left)}</span>}
              onOpen={() => setOpen(race)}
            />
          ))}
        </ul>
      ) : <p className="subtle">{r.none}</p>}
      {open && <RaceSheet race={open === 'new' ? null : open} plan={plan} onClose={() => setOpen(null)} />}
    </section>
  );
}

function RaceSheet({ race, plan, onClose }: { race: Race | null; plan: Plan; onClose: () => void }) {
  const r = useT().plan.races;
  const setup = usePlanSetup();
  return (
    <Sheet name={race ? r.edit : r.add} title={race ? race.name : r.addTitle} text={race ? undefined : r.addText} onClose={onClose}>
      {queryState([setup], !!setup.data)}
      {setup.data && <RaceForm race={race} plan={plan} setup={setup.data} onDone={onClose} />}
    </Sheet>
  );
}

function RaceForm({ race, plan, setup, onDone }: { race: Race | null; plan: Plan; setup: PlanSetup; onDone: () => void }) {
  const t = useT();
  const r = t.plan.races;
  const { toast, confirm } = useFeedback();
  const change = useChangeSetup();
  const [value, setValue] = useState(() => {
    if (race) return { sport: race.sport, format: race.format, day: race.day, name: race.name };
    const main = plan.goal?.sport ?? plan.block?.sport ?? setup.suggestion.sport;
    // Next to triathlon it is most often a run
    const sport = main === 'triathlon' ? 'running' : main;
    return { sport, format: setup.sports[sport][0], day: '', name: '' };
  });
  // Hours and minutes read like minutes and seconds: 1:45 → 105
  const [time, setTime] = useState(pace(race?.minutes ?? null));
  const [problem, setProblem] = useState<string | null>(null);
  const run = (what: SetupChange, message: string) =>
    change.mutate([what], {
      onSuccess: () => {
        toast(message);
        onDone();
      },
    });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const minutes = readPace(time);
    const wrong = Number.isNaN(minutes) || (minutes !== null && minutes < 5) ? r.timeProblem : null;
    setProblem(wrong);
    if (!wrong) run({ what: 'race', id: race?.id, data: { ...value, minutes } }, r.saved);
  };
  const remove = async (there: Race) => {
    if (await confirm(r.removeConfirm(there.name), { confirmLabel: r.remove, danger: true })) run({ what: 'remove', path: `races/${there.id}` }, r.removed);
  };
  const error = problem ?? (change.isError ? errorText(change.error) : null);
  return (
    <form className="form" onSubmit={submit}>
      <RaceFields setup={setup} value={value} min={plan.today} max={addDays(plan.today, 730)} onChange={setValue} />
      <label className="field">
        <span>{r.time}</span>
        <input value={time} maxLength={5} placeholder="0:00" onChange={(e) => setTime(e.target.value)} />
        <span className="hint">{r.timeHint(hours(setup.race_minutes[value.sport][value.format] * 60))}</span>
      </label>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="button-row mt-0">
        <button type="submit" className="button primary" disabled={change.isPending}>{r.save}</button>
        {race && <button type="button" className="button danger" disabled={change.isPending} onClick={() => void remove(race)}>{r.remove}</button>}
      </div>
    </form>
  );
}
