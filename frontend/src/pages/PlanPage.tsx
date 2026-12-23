import { Link, useSearchParams } from 'react-router-dom';
import type { ActivityRow, Plan, PlannedSession, SeasonWeek } from '../lib/types';
import { errorText } from '../lib/api';
import { addDays, mondayOf, validDay, weekNumber } from '../lib/dates';
import { sessionKind, sessionSport, weekNotes } from '../lib/plan';
import { duration, hours, kindName } from '../lib/training';
import { useFormat } from '../hooks/useFormat';
import { useMakeWeek, usePlan } from '../hooks/usePlan';
import { useSeasonWords } from '../hooks/useSeasonWords';
import { useSession } from '../hooks/useSession';
import { useT } from '../i18n';
import { useFeedback } from '../components/feedback-context';
import { GoalCard, SuggestionCard } from '../components/GoalCard';
import { ChartIcon, CheckIcon, ChevronLeftIcon, ChevronRightIcon, FlagIcon, InfoIcon, ScaleIcon, SkipIcon } from '../components/Icons';
import { queryState } from '../components/queryState';
import { Races } from '../components/Races';
import { SettingRow } from '../components/SettingRow';
import { SportMark } from '../components/Sport';

/** A week of the plan, day by day, with what was done, and the weeks after it. */
export function PlanPage() {
  const t = useT();
  const f = useFormat();
  const me = useSession();
  const [params] = useSearchParams();
  const asked = validDay(params.get('week'));
  const start = mondayOf(asked ?? me.today);
  const plan = usePlan(asked ? start : undefined);
  const words = useSeasonWords(plan.data, start);
  const to = (week: string) => (week === mondayOf(me.today) ? '/plan' : `/plan?week=${week}`);
  const ready = !!plan.data?.season && !!(plan.data.goal || plan.data.block);
  return (
    <>
      <div className="page-head plan-head">
        <div>
          <h1>{t.plan.title}</h1>
          <p className="subtle">{[words, f.range(start, addDays(start, 6))].filter(Boolean).join(' · ')}</p>
        </div>
        <div className="button-row">
          <Link className="button icon" to={to(addDays(start, -7))} aria-label={t.plan.previous} replace><ChevronLeftIcon /></Link>
          {start !== mondayOf(me.today) && <Link className="button" to="/plan" replace>{t.plan.thisWeek}</Link>}
          <Link className="button icon" to={to(addDays(start, 7))} aria-label={t.plan.next} replace><ChevronRightIcon /></Link>
        </div>
      </div>
      {queryState([plan], !!plan.data)}
      {plan.data && (
        <>
          {!ready && <GoalCard plan={plan.data} />}
          {(ready || plan.data.week || plan.data.extra.length > 0) && <Week key={plan.data.start} plan={plan.data} />}
          {ready && plan.data.block && plan.data.suggestion && <SuggestionCard suggestion={plan.data.suggestion} today={plan.data.today} next second />}
          {(ready || plan.data.races.length > 0) && <Races plan={plan.data} />}
          {ready && <Ahead plan={plan.data} />}
          {plan.data.has_profile && (
            <ul className="group more">
              <SettingRow icon={<ChartIcon />} title={t.plan.review.title} value={t.plan.review.what} to={start < mondayOf(me.today) ? `/plan/review?week=${start}` : '/plan/review'} />
              <SettingRow icon={<ScaleIcon />} title={t.plan.change} value={t.plan.changeWhat} to="/plan/setup" />
            </ul>
          )}
        </>
      )}
    </>
  );
}

function Week({ plan }: { plan: Plan }) {
  const t = useT();
  const f = useFormat();
  const { toast, confirm } = useFeedback();
  const make = useMakeWeek();
  const { week } = plan;
  const run = () => make.mutate(plan.start, { onSuccess: () => toast(t.plan.made) });
  const again = async () => {
    if (await confirm(t.plan.againConfirm, { confirmLabel: t.plan.again })) run();
  };
  const days = Array.from({ length: 7 }, (_, index) => addDays(plan.start, index));
  const notes = week ? weekNotes(week.notes, t) : [];
  return (
    <section aria-label={t.plan.days} className="plan-week">
      {!week && plan.season && <p className="subtle">{plan.can_make ? t.plan.notMadeOpen : plan.end < plan.today ? t.plan.noPlanThen : t.plan.notMade}</p>}
      {(week || plan.extra.length > 0) && (
        <ol className="weekstrip stacked">
          {days.map((day) => (
            <li key={day} className={day === plan.today ? 'now' : undefined} aria-current={day === plan.today ? 'date' : undefined}>
              <h3><span aria-hidden="true" className="weekday">{f.weekday(day)}</span> <span aria-hidden="true">{Number(day.slice(8))}</span><span className="sr-only">{f.long(day)}</span></h3>
              <Day plan={plan} day={day} />
            </li>
          ))}
        </ol>
      )}
      {week?.hard_in_a_row && <p className="notice"><InfoIcon /><span>{t.plan.hardInARow}</span></p>}
      {notes.map((note) => <p key={note} className="subtle small">{note}</p>)}
      {(week || plan.can_make) && (
        <div className="button-row between">
          {week && <p className="m-0"><span className="sr-only">{t.plan.sumLabel}: </span>{t.plan.sum(hours(week.minutes_done * 60), hours(week.minutes_planned * 60))}</p>}
          {plan.can_make && (
            <button type="button" className={week ? 'button quiet' : 'button primary'} disabled={make.isPending} onClick={() => (week ? void again() : run())}>
              {week ? t.plan.again : t.plan.make}
            </button>
          )}
        </div>
      )}
      {make.isError && <p className="error" role="alert">{errorText(make.error)}</p>}
    </section>
  );
}

function Day({ plan, day }: { plan: Plan; day: string }) {
  const t = useT();
  const sessions = plan.week?.sessions.filter((session) => session.day === day) ?? [];
  const extra = plan.extra.filter((activity) => activity.started_local.startsWith(day));
  const race = plan.goal?.day === day ? plan.goal : null;
  if (sessions.length + extra.length === 0 && !race) return plan.week ? <p className="entry subtle">{t.plan.rest}</p> : null;
  return (
    <>
      {race && <p className="entry race"><FlagIcon /><span>{race.name}</span></p>}
      {sessions.map((session) => <Entry key={session.id} session={session} />)}
      {extra.map((activity) => <Extra key={activity.id} activity={activity} />)}
    </>
  );
}

function Entry({ session }: { session: PlannedSession }) {
  const t = useT();
  const { state } = session;
  const kind = sessionKind(session, t);
  // Done: how long it really took, when a watch knows
  const seconds = session.activity?.seconds ?? session.minutes * 60;
  return (
    <Link className={`entry ${state}`} to={`/plan/sessions/${session.id}`} viewTransition>
      <SportMark group={session.group} />
      <span className="what">
        <span className="name">{sessionSport(session, t)}</span>{' '}
        <span className="how">{[kind, hours(seconds)].filter(Boolean).join(' · ')}</span>
      </span>
      {state === 'done' && <CheckIcon />}
      {state === 'planned' && session.kind === 'race' && <FlagIcon />}
      {state === 'skipped' && <SkipIcon />}
      <span className={state === 'planned' ? 'sr-only' : state === 'done' ? 'sr-only' : 'word'}>{t.plan.states[state]}</span>
    </Link>
  );
}

function Extra({ activity }: { activity: ActivityRow }) {
  const t = useT();
  return (
    <Link className="entry done" to={`/activities/${activity.id}`} state={{ from: '/plan' }} viewTransition>
      <SportMark group={activity.group} />
      <span className="what">
        <span className="name">{kindName(activity, t)}</span>{' '}
        <span className="how">{hours(activity.seconds)} · {t.plan.unplanned}</span>
      </span>
      <CheckIcon />
      <span className="sr-only">{t.plan.states.done}, {duration(activity.seconds)}</span>
    </Link>
  );
}

/** The frame of the season: how much, how hard, when it is easier. Sessions come week by week. */
function Ahead({ plan }: { plan: Plan }) {
  const t = useT();
  const f = useFormat();
  const weeks = plan.season!.weeks;
  const next = weeks.filter((week) => week.start > plan.start).slice(0, 3);
  const after = plan.next_block;
  return (
    <>
      {(next.length > 0 || after) && (
        <>
          <h2 className="label">{t.plan.ahead}</h2>
          <ul className="group">
            {next.map((week) => <SeasonRow key={week.start} week={week} />)}
            {after && (
              <SettingRow
                icon={<FlagIcon />}
                title={`${t.plan.block.then}: ${t.plan.focuses[after.focus].name}`}
                value={`${t.plan.block.weeks(after.weeks)} · ${t.plan.block.from(f.dayMonth(after.start))}`}
                to="/plan/setup/goal"
              />
            )}
          </ul>
        </>
      )}
      <details className="card season">
        <summary><h2 className="inline">{plan.goal ? t.plan.wholeSeason : t.plan.allWeeks}</h2></summary>
        <ul className="list">{weeks.map((week) => <SeasonRow key={week.start} week={week} now={week.start === mondayOf(plan.today)} />)}</ul>
      </details>
    </>
  );
}

function SeasonRow({ week, now }: { week: SeasonWeek; now?: boolean }) {
  const t = useT();
  const f = useFormat();
  return (
    <li>
      <Link className="row" to={`/plan?week=${week.start}`} aria-current={now ? 'date' : undefined}>
        <span className="main">
          <span className="title">{[t.plan.calendarWeek(weekNumber(week.start)), week.focus ? t.plan.focuses[week.focus].name : t.plan.phases[week.phase]].join(' · ')}</span>
          <span className="meta">{f.range(week.start, addDays(week.start, 6))}</span>
        </span>
        {week.race && <span className="badge accent">{t.plan.raceWeek}</span>}
        {week.side_race && <span className="badge"><FlagIcon />{t.plan.sideRace}</span>}
        {week.recovery && <span className="badge">{t.plan.recoveryWeek}</span>}
        {now && <span className="badge accent">{t.plan.thisWeek}</span>}
        <span className="tail">{t.plan.hoursShort(hours(week.minutes * 60))}</span>
      </Link>
    </li>
  );
}
