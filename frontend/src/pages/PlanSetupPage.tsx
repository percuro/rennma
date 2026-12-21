import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { apiFetch, errorText } from '../lib/api';
import { addDays } from '../lib/dates';
import { MODALITIES, pace, readPace } from '../lib/plan';
import type { Means, Modality, PlanSetup, Thresholds, TrainingProfile } from '../lib/types';
import { useFormat } from '../hooks/useFormat';
import { PLAN_KEY, SETUP_KEY, usePlanSetup } from '../hooks/usePlan';
import { useSession } from '../hooks/useSession';
import { useT, type Messages } from '../i18n';
import { useFeedback } from '../components/feedback-context';
import { ArrowUpIcon, ChevronLeftIcon } from '../components/Icons';
import { queryState } from '../components/queryState';
import { CalendarFeed } from './CalendarFeed';

const WEEK = [0, 1, 2, 3, 4, 5, 6];
const MONTHS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12];
/** A Monday, to name weekdays with */
const MONDAY = '2026-12-21';

/** What the person trains for and with: the two things a plan is made from. */
export function PlanSetupPage() {
  const t = useT();
  const setup = usePlanSetup();
  return (
    <>
      <Link className="back" to="/plan" viewTransition><ChevronLeftIcon />{t.plan.session.back}</Link>
      <div className="page-head">
        <h1>{t.plan.setup.title}</h1>
        {setup.data?.goal && setup.data.profile && <p className="subtle">{t.plan.setup.intro}</p>}
      </div>
      {queryState([setup], !!setup.data)}
      {setup.data && <SetupForm setup={setup.data} />}
      {setup.data?.goal && setup.data.profile && <CalendarFeed />}
    </>
  );
}

/** A means while it is edited: chosen or not, and its limits */
interface Row extends Means {
  on: boolean;
}

const FRESH: Pick<TrainingProfile, 'hours_now' | 'hours_peak' | 'days' | 'long_day'> = { hours_now: 4, hours_peak: 7, days: [1, 3, 5, 6], long_day: 6 };
const row = (modality: Modality): Row => ({ modality, on: false, months: null, min_sessions: 0, max_sessions: null });

function rowsOf(profile: TrainingProfile | null): Row[] {
  const chosen = profile?.means.map((means) => ({ ...means, on: true })) ?? [];
  return [...chosen, ...MODALITIES.filter((modality) => !chosen.some((means) => means.modality === modality)).map(row)];
}

function SetupForm({ setup }: { setup: PlanSetup }) {
  const t = useT();
  const s = t.plan.setup;
  const me = useSession();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { toast, confirm } = useFeedback();
  const [goal, setGoal] = useState(() => ({
    sport: setup.goal?.sport ?? 'running',
    format: setup.goal?.format ?? setup.sports[setup.goal?.sport ?? 'running'][0],
    day: setup.goal?.day ?? '',
    name: setup.goal?.name ?? '',
  }));
  const [rows, setRows] = useState(() => rowsOf(setup.profile));
  const [time, setTime] = useState(() => {
    const { hours_now, hours_peak, days, long_day } = setup.profile ?? FRESH;
    return { hours_now: String(hours_now), hours_peak: String(hours_peak), days, long_day };
  });
  const known = setup.profile?.thresholds;
  const [limits, setLimits] = useState(() => ({
    heart_rate: known?.heart_rate ? String(known.heart_rate) : '',
    run_pace: pace(known?.run_pace ?? null),
    swim_pace: pace(known?.swim_pace ?? null),
    power: known?.power ? String(known.power) : '',
  }));
  const [problem, setProblem] = useState<string | null>(null);

  const save = useMutation({
    mutationFn: async (profile: object) => {
      // The goal last: with it the week is planned from what was saved before
      await apiFetch('/v1/plan/profile', { method: 'PUT', body: JSON.stringify(profile) });
      return apiFetch<PlanSetup>('/v1/plan/goal', { method: 'PUT', body: JSON.stringify(goal) });
    },
    onSuccess: async (data) => {
      queryClient.setQueryData(SETUP_KEY, data);
      await queryClient.invalidateQueries({ queryKey: PLAN_KEY });
      toast(s.saved);
      navigate('/plan', { viewTransition: true });
    },
  });
  const remove = useMutation({
    mutationFn: () => apiFetch<void>('/v1/plan/goal', { method: 'DELETE' }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: PLAN_KEY });
      toast(s.removed);
      navigate('/plan', { viewTransition: true });
    },
  });

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const means = rows.filter((entry) => entry.on).map(({ modality, months, min_sessions, max_sessions }) => ({ modality, months, min_sessions, max_sessions }));
    const thresholds: Thresholds = {
      heart_rate: limits.heart_rate ? Number(limits.heart_rate) : null,
      run_pace: readPace(limits.run_pace),
      swim_pace: readPace(limits.swim_pace),
      power: limits.power ? Number(limits.power) : null,
    };
    const [now, peak] = [Number(time.hours_now.replace(',', '.')), Number(time.hours_peak.replace(',', '.'))];
    const wrong =
      !means.some((entry) => entry.modality !== 'strength') ? s.problems.means
      : means.some((entry) => entry.months?.length === 0) ? s.problems.months
      : means.some((entry) => entry.max_sessions !== null && entry.max_sessions < entry.min_sessions) ? s.problems.limits
      : time.days.length === 0 ? s.problems.days
      : !(peak >= now) ? s.problems.hours
      : [thresholds.run_pace, thresholds.swim_pace].some((value) => Number.isNaN(value)) ? s.problems.pace
      : null;
    setProblem(wrong);
    if (!wrong) save.mutate({ hours_now: now, hours_peak: peak, days: time.days, long_day: time.long_day, means, thresholds });
  };
  const ask = async () => {
    if (await confirm(s.removeConfirm, { confirmLabel: s.remove, danger: true })) remove.mutate();
  };

  return (
    <form className="form" onSubmit={submit}>
      <fieldset className="card form plain">
        <legend className="sr-only">{s.goal}</legend>
        <h2 className="m-0" aria-hidden="true">{s.goal}</h2>
        <div className="grid-2">
          <label className="field">
            <span>{s.sport}</span>
            <select value={goal.sport} onChange={(e) => setGoal({ ...goal, sport: e.target.value, format: setup.sports[e.target.value][0] })}>
              {Object.keys(setup.sports).map((sport) => <option key={sport} value={sport}>{s.sports[sport] ?? sport}</option>)}
            </select>
          </label>
          <label className="field">
            <span>{s.format}</span>
            <select value={goal.format} onChange={(e) => setGoal({ ...goal, format: e.target.value })}>
              {setup.sports[goal.sport].map((format) => <option key={format} value={format}>{s.formats[`${goal.sport}.${format}`] ?? format}</option>)}
            </select>
          </label>
        </div>
        <label className="field">
          <span>{s.day}</span>
          <input type="date" required value={goal.day} min={addDays(me.today, 1)} max={addDays(me.today, 730)} onChange={(e) => setGoal({ ...goal, day: e.target.value })} />
        </label>
        <label className="field">
          <span>{s.name}</span>
          <input value={goal.name} maxLength={80} placeholder={s.nameHint} onChange={(e) => setGoal({ ...goal, name: e.target.value })} />
        </label>
      </fieldset>

      <MeansCard rows={rows} setRows={setRows} />

      <fieldset className="card form plain">
        <legend className="sr-only">{s.time}</legend>
        <h2 className="m-0" aria-hidden="true">{s.time}</h2>
        <div className="grid-2 bottom">
          <label className="field">
            <span>{s.hoursNow}</span>
            <input type="number" inputMode="decimal" required min={1} max={30} step={0.5} value={time.hours_now} onChange={(e) => setTime({ ...time, hours_now: e.target.value })} />
          </label>
          <label className="field">
            <span>{s.hoursPeak}</span>
            <input type="number" inputMode="decimal" required min={1} max={30} step={0.5} value={time.hours_peak} onChange={(e) => setTime({ ...time, hours_peak: e.target.value })} />
          </label>
        </div>
        <p className="hint m-0">{s.hoursHint}</p>
        <Choice label={s.days}>
          {WEEK.map((day) => {
            const on = time.days.includes(day);
            const days = on ? time.days.filter((other) => other !== day) : [...time.days, day].sort();
            return (
              <DayChip key={day} day={day} on={on} onClick={() => setTime({ ...time, days, long_day: days.includes(time.long_day) ? time.long_day : (days.at(-1) ?? time.long_day) })} />
            );
          })}
        </Choice>
        <Choice label={s.longDay}>
          {time.days.map((day) => <DayChip key={day} day={day} on={time.long_day === day} onClick={() => setTime({ ...time, long_day: day })} />)}
        </Choice>
      </fieldset>

      <fieldset className="card form plain">
        <legend className="sr-only">{s.thresholds}</legend>
        <h2 className="m-0" aria-hidden="true">{s.thresholds}</h2>
        <p className="hint m-0">{s.thresholdsHint}</p>
        <div className="grid-2 bottom">
          <Limit label={s.heartRate} value={limits.heart_rate} number={[90, 220]} onChange={(heart_rate) => setLimits({ ...limits, heart_rate })} />
          <Limit label={s.power} value={limits.power} number={[50, 600]} stale={setup.profile?.stale.includes('power')} onChange={(power) => setLimits({ ...limits, power })} />
          <Limit label={s.runPace} value={limits.run_pace} stale={setup.profile?.stale.includes('run_pace')} onChange={(run_pace) => setLimits({ ...limits, run_pace })} />
          <Limit label={s.swimPace} value={limits.swim_pace} stale={setup.profile?.stale.includes('swim_pace')} onChange={(swim_pace) => setLimits({ ...limits, swim_pace })} />
        </div>
      </fieldset>

      {(problem || save.isError || remove.isError) && <p className="error" role="alert">{problem ?? errorText(save.error ?? remove.error)}</p>}
      <div className="button-row mt-0">
        <button type="submit" className="button primary" disabled={save.isPending}>{s.save}</button>
        {setup.goal && <button type="button" className="button danger" disabled={remove.isPending} onClick={() => void ask()}>{s.remove}</button>}
      </div>
    </form>
  );
}

function Limit({ label, value, number, stale, onChange }: { label: string; value: string; number?: [number, number]; stale?: boolean; onChange: (value: string) => void }) {
  const t = useT();
  return (
    <label className="field">
      <span>{label}</span>
      {number
        ? <input type="number" inputMode="numeric" min={number[0]} max={number[1]} value={value} onChange={(e) => onChange(e.target.value)} />
        : <input value={value} maxLength={5} placeholder="0:00" onChange={(e) => onChange(e.target.value)} />}
      {stale && <span className="hint">{t.plan.setup.stale}</span>}
    </label>
  );
}

function Choice({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div role="group" aria-label={label} className="field">
      <span aria-hidden="true">{label}</span>
      <div className="chips">{children}</div>
    </div>
  );
}

function DayChip({ day, on, onClick }: { day: number; on: boolean; onClick: () => void }) {
  const f = useFormat();
  const iso = addDays(MONDAY, day);
  return <button type="button" className="chip" aria-pressed={on} onClick={onClick}>{f.weekday(iso)}<span className="sr-only">, {f.long(iso).split(/[, ]/)[0]}</span></button>;
}

/** The sports, the preferred one first; what is chosen can be limited to months and to a number a week. */
function MeansCard({ rows, setRows }: { rows: Row[]; setRows: (rows: Row[]) => void }) {
  const t = useT();
  const s = t.plan.setup;
  const change = (modality: Modality, values: Partial<Row>) => setRows(rows.map((entry) => (entry.modality === modality ? { ...entry, ...values } : entry)));
  const toggle = (entry: Row) => {
    // What is chosen stands above the rest, in the order of preference
    const rest = rows.filter((other) => other !== entry);
    const next = { ...entry, on: !entry.on };
    setRows([...rest.filter((other) => other.on), next, ...rest.filter((other) => !other.on)]);
  };
  const up = (index: number) => {
    const next = [...rows];
    [next[index - 1], next[index]] = [next[index], next[index - 1]];
    setRows(next);
  };
  return (
    <fieldset className="card form plain">
      <legend className="sr-only">{s.means}</legend>
      <h2 className="m-0" aria-hidden="true">{s.means}</h2>
      <p className="hint m-0">{s.meansHint}</p>
      <ul className="list means">
        {rows.map((entry, index) => {
          const name = t.plan.modalities[entry.modality];
          return (
            <li key={entry.modality}>
              <div className="means-head">
                <label className="check">
                  <input type="checkbox" checked={entry.on} onChange={() => toggle(entry)} />
                  <span>{name}</span>
                </label>
                {entry.on && index > 0 && <button type="button" className="icon-button" aria-label={s.up(name)} onClick={() => up(index)}><ArrowUpIcon /></button>}
              </div>
              {entry.on && (
                <details>
                  <summary><span>{s.limits}<span className="sr-only">, {name}</span>: {summary(entry, t)}</span></summary>
                  <div className="form">
                    <label className="check">
                      <input type="checkbox" checked={entry.months !== null} onChange={(e) => change(entry.modality, { months: e.target.checked ? [] : null })} />
                      <span>{s.onlyMonths}</span>
                    </label>
                    {entry.months !== null && <Months entry={entry} change={(months) => change(entry.modality, { months })} />}
                    <div className="grid-2">
                      <label className="field">
                        <span>{s.min}</span>
                        <select value={entry.min_sessions} onChange={(e) => change(entry.modality, { min_sessions: Number(e.target.value) })}>
                          {[0, 1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n || s.noLimit}</option>)}
                        </select>
                      </label>
                      <label className="field">
                        <span>{s.max}</span>
                        <select value={entry.max_sessions ?? ''} onChange={(e) => change(entry.modality, { max_sessions: e.target.value ? Number(e.target.value) : null })}>
                          <option value="">{s.noLimit}</option>
                          {[1, 2, 3, 4, 5, 6, 7].map((n) => <option key={n} value={n}>{n}</option>)}
                        </select>
                      </label>
                    </div>
                  </div>
                </details>
              )}
            </li>
          );
        })}
      </ul>
    </fieldset>
  );
}

function summary(entry: Row, t: Messages): string {
  const s = t.plan.setup;
  const { min_sessions: min, max_sessions: max } = entry;
  return [entry.months === null ? s.allYear : s.onlyMonths, min > 0 && `≥ ${min}`, max !== null && `≤ ${max}`].filter(Boolean).join(', ');
}

function Months({ entry, change }: { entry: Row; change: (months: number[]) => void }) {
  const t = useT();
  const f = useFormat();
  const months = entry.months ?? [];
  return (
    <Choice label={t.plan.setup.months}>
      {MONTHS.map((month) => {
        const on = months.includes(month);
        const iso = `2026-${String(month).padStart(2, '0')}-01`;
        return (
          <button key={month} type="button" className="chip" aria-pressed={on} onClick={() => change(on ? months.filter((other) => other !== month) : [...months, month].sort((a, b) => a - b))}>
            {f.monthShort(iso)}<span className="sr-only">, {f.month(iso).split(' ')[0]}</span>
          </button>
        );
      })}
    </Choice>
  );
}
