import { useState, type FormEvent } from 'react';
import { Link, Navigate, useNavigate, useParams } from 'react-router-dom';
import { errorText } from '../lib/api';
import { weekdayDate } from '../lib/dates';
import { pace, raceKind } from '../lib/plan';
import type { PlanSetup } from '../lib/types';
import { useFormat } from '../hooks/useFormat';
import { useChangeSetup, usePlanSetup, type SetupChange } from '../hooks/usePlan';
import { useSession } from '../hooks/useSession';
import { useT } from '../i18n';
import { useFeedback } from '../components/feedback-context';
import { CalendarIcon, ChevronLeftIcon, ClockIcon, FlagIcon, PulseIcon, ShoeIcon } from '../components/Icons';
import { queryState } from '../components/queryState';
import { SettingRow } from '../components/SettingRow';
import { CalendarFeed } from './CalendarFeed';
import { aimChange, draftOf, problemOf, profileChange, STEPS, type Step as StepName } from './setup/draft';
import { Step } from './setup/Step';

const HERE = '/plan/setup';

/**
 * What the person trains for and with. The first time one question after the other; after that an
 * overview of what is set, and each part on a page of its own.
 */
export function PlanSetupPage() {
  const t = useT();
  const step = useParams().step as StepName | undefined;
  const setup = usePlanSetup();
  if (step && !STEPS.includes(step)) return <Navigate to={HERE} replace />;
  return setup.data ? <Setup setup={setup.data} step={step} /> : (
    <>
      <BackLink to="/plan" label={t.plan.session.back} />
      <div className="page-head"><h1>{t.plan.setup.title}</h1></div>
      {queryState([setup], false)}
    </>
  );
}

function Setup({ setup, step }: { setup: PlanSetup; step?: StepName }) {
  // For as long as the page is open: saving the first time must not turn it into the overview
  const [first] = useState(!setup.profile);
  if (first) return <Wizard setup={setup} step={step ?? 'goal'} />;
  return step ? <Editor key={step} setup={setup} step={step} /> : <Overview setup={setup} />;
}

function BackLink({ to, label }: { to: string; label: string }) {
  return <Link className="back" to={to} viewTransition><ChevronLeftIcon />{label}</Link>;
}

/** The first time: four questions, the last of them free to leave out. */
function Wizard({ setup, step }: { setup: PlanSetup; step: StepName }) {
  const t = useT();
  const s = t.plan.setup;
  const me = useSession();
  const navigate = useNavigate();
  const { toast } = useFeedback();
  const [draft, setDraft] = useState(() => draftOf(setup, me.today));
  const [problem, setProblem] = useState<string | null>(null);
  const save = useChangeSetup();
  const index = STEPS.indexOf(step);
  const last = index === STEPS.length - 1;
  const go = (to: StepName) => navigate(`${HERE}/${to}`, { viewTransition: true });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    // Opened in the middle, or reloaded there: what comes before may be empty
    const wrong = STEPS.slice(0, index + 1).find((entry) => problemOf(entry, draft, t));
    setProblem(wrong ? problemOf(wrong, draft, t) : null);
    if (wrong) return wrong === step ? undefined : go(wrong);
    if (!last) return go(STEPS[index + 1]);
    // What it is for comes last: with it the week is planned from what was saved before
    save.mutate([profileChange(draft), aimChange(draft)], {
      onSuccess: () => {
        toast(t.plan.block.taken);
        navigate('/plan', { viewTransition: true });
      },
    });
  };
  return (
    <>
      <BackLink to={index === 0 ? '/plan' : `${HERE}/${STEPS[index - 1]}`} label={index === 0 ? t.plan.session.back : s.back} />
      <div className="page-head">
        <p className="kicker">{s.step(index + 1, STEPS.length)}</p>
        <h1>{s[step]}</h1>
        <div className="segments steps-done" aria-hidden="true">{STEPS.map((entry, at) => <i key={entry} className={at <= index ? 'on' : undefined} />)}</div>
      </div>
      <form className="form" onSubmit={submit} key={step}>
        <div className="card form"><Step step={step} setup={setup} draft={draft} setDraft={setDraft} /></div>
        <Problem text={problem ?? (save.isError ? errorText(save.error) : null)} />
        <div className="button-row wide mt-0">
          <button type="submit" className="button primary" disabled={save.isPending}>{last ? s.save : s.next}</button>
        </div>
      </form>
    </>
  );
}

const Problem = ({ text }: { text: string | null }) => (text ? <p className="error" role="alert">{text}</p> : null);

/** One part of what is set. What was not saved is gone with the page. */
function Editor({ setup, step }: { setup: PlanSetup; step: StepName }) {
  const t = useT();
  const s = t.plan.setup;
  const me = useSession();
  const navigate = useNavigate();
  const { toast, confirm } = useFeedback();
  const [draft, setDraft] = useState(() => draftOf(setup, me.today));
  const [problem, setProblem] = useState<string | null>(null);
  const save = useChangeSetup();
  const run = (change: SetupChange, message: string, to = HERE) =>
    save.mutate([change], {
      onSuccess: () => {
        toast(message);
        navigate(to, { viewTransition: true });
      },
    });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const wrong = problemOf(step, draft, t);
    setProblem(wrong);
    if (!wrong) run(step === 'goal' ? aimChange(draft) : profileChange(draft), s.saved);
  };
  const remove = async () => {
    const goal = !!setup.goal;
    if (!(await confirm(goal ? s.removeConfirm : s.endConfirm, { confirmLabel: goal ? s.remove : s.end, danger: true }))) return;
    run({ what: 'remove', path: goal ? 'goal' : 'block' }, goal ? s.removed : s.ended, '/plan');
  };
  return (
    <>
      <BackLink to={HERE} label={s.title} />
      <div className="page-head"><h1>{s[step]}</h1></div>
      <form className="form" onSubmit={submit}>
        <div className="card form"><Step step={step} setup={setup} draft={draft} setDraft={setDraft} /></div>
        <Problem text={problem ?? (save.isError ? errorText(save.error) : null)} />
        <div className="button-row wide mt-0">
          <button type="submit" className="button primary" disabled={save.isPending}>{s.save}</button>
          {step === 'goal' && (setup.goal || setup.block) && (
            <button type="button" className="button danger" disabled={save.isPending} onClick={() => void remove()}>{setup.goal ? s.remove : s.end}</button>
          )}
        </div>
      </form>
    </>
  );
}

/** What is set, in words; nothing is edited here. */
function Overview({ setup }: { setup: PlanSetup }) {
  const t = useT();
  const f = useFormat();
  const s = t.plan.setup;
  const b = t.plan.block;
  const [feed, setFeed] = useState(false);
  const { goal, block, suggestion } = setup;
  const profile = setup.profile!;
  const { heart_rate, power, run_pace, swim_pace } = profile.thresholds;
  const limits = [
    heart_rate && `${s.short.heart_rate} ${heart_rate}`,
    power && `${s.short.power} ${power} W`,
    run_pace && `${s.short.run_pace} ${pace(run_pace)}`,
    swim_pace && `${s.short.swim_pace} ${pace(swim_pace)}`,
  ].filter(Boolean);
  const hour = (value: number) => f.decimal(value, value % 1 ? 1 : 0);
  return (
    <>
      <BackLink to="/plan" label={t.plan.session.back} />
      <div className="page-head">
        <h1>{s.title}</h1>
        <p className="subtle">{s.intro}</p>
      </div>
      <ul className="group">
        <SettingRow
          icon={<FlagIcon />}
          title={goal || !block ? s.rows.goal : s.rows.block}
          value={
            goal ? [goal.name, raceKind(goal, t), f.date(goal.day)].join(' · ')
            : block ? [t.plan.focuses[block.focus].name, s.sports[block.sport] ?? block.sport, block.renews ? b.renews : b.until(f.dayMonth(block.end))].join(' · ')
            : `${b.suggested}: ${t.plan.focuses[suggestion.focus].name}, ${b.weeks(suggestion.weeks)}`
          }
          to={`${HERE}/goal`}
        />
      </ul>
      <h2 className="label">{s.training}</h2>
      <ul className="group">
        <SettingRow icon={<ShoeIcon />} title={s.rows.means} value={profile.means.map((means) => t.plan.modalities[means.modality]).join(', ')} to={`${HERE}/means`} />
        <SettingRow icon={<ClockIcon />} title={s.rows.time} value={`${s.hoursValue(hour(profile.hours_now), hour(profile.hours_peak))} · ${profile.days.map((day) => f.weekday(weekdayDate(day))).join(', ')}`} to={`${HERE}/time`} />
        <SettingRow
          icon={<PulseIcon />}
          title={s.rows.thresholds}
          value={limits.join(' · ') || s.noThresholds}
          badge={profile.stale.length > 0 && <span className="badge warn">{s.someStale}</span>}
          to={`${HERE}/thresholds`}
        />
      </ul>
      {(goal || block) && (
        <>
          <h2 className="label">{t.calendar.label}</h2>
          <ul className="group"><SettingRow icon={<CalendarIcon />} title={t.calendar.title} value={t.calendar.short} onOpen={() => setFeed(true)} /></ul>
        </>
      )}
      {feed && <CalendarFeed onClose={() => setFeed(false)} />}
    </>
  );
}
