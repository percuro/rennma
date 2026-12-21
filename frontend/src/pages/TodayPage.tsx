import type { Plan, Today } from '../lib/types';
import { weekNumber } from '../lib/dates';
import { sessionKind, sessionSport } from '../lib/plan';
import { distance, duration, hours, kindName } from '../lib/training';
import { useFormat } from '../hooks/useFormat';
import { useGarmin } from '../hooks/useGarmin';
import { usePlan } from '../hooks/usePlan';
import { useSession } from '../hooks/useSession';
import { useRecovery } from '../hooks/useRecovery';
import { useToday } from '../hooks/useTraining';
import { useT } from '../i18n';
import { Columns, Legend } from '../components/Columns';
import { GoalCard } from '../components/GoalCard';
import { GarminNotice, SyncLine } from '../components/GarminState';
import { CalendarIcon, ChartIcon, CheckIcon, ClockIcon, HeartIcon, PulseIcon } from '../components/Icons';
import { queryState } from '../components/queryState';
import { SportMark } from '../components/Sport';
import { Tile } from '../components/Tile';
import { partsInWords } from '../components/chart-words';

/** The goal, today's session, how ready one is, and the running week. Without a plan, the last session. */
export function TodayPage() {
  const t = useT();
  const f = useFormat();
  const me = useSession();
  const garmin = useGarmin();
  const today = useToday();
  const plan = usePlan();
  const planned = plan.data?.week ? plan.data : null;
  const day = today.data?.date ?? me.today;
  // Nothing connected and nothing here: no charts without a single number
  const empty = garmin.data?.state === 'none' && garmin.data.activities === 0;
  return (
    <>
      <div className="page-head">
        <p className="kicker">{t.today.weekNumber(weekNumber(day))}</p>
        <h1 data-title={t.today.title}>{f.long(day)}</h1>
      </div>
      <GarminNotice />
      {plan.data && <GoalCard plan={plan.data} second={empty} />}
      {!empty && <SyncLine />}
      {(!empty || planned) && queryState([today], !!today.data)}
      {today.data && (!empty || planned) && (
        <div className="tiles">
          {planned && <TodaysSession plan={planned} />}
          <Form />
          {!empty && <Volume data={today.data} plan={planned} />}
          {!empty && <Load data={today.data} />}
          {!empty && !planned && <LastSession data={today.data} />}
        </div>
      )}
    </>
  );
}

/** What the plan has for today; on a day of rest, what comes next. */
function TodaysSession({ plan }: { plan: Plan }) {
  const t = useT();
  const f = useFormat();
  const w = t.plan.today;
  const sessions = plan.week!.sessions.filter((session) => session.state !== 'skipped');
  const here = sessions.filter((session) => session.day === plan.today);
  const now = here.find((session) => session.state !== 'done') ?? here[0];
  const others = here.filter((session) => session !== now && session.state !== 'done').length;
  const next = sessions.find((session) => session.day > plan.today);
  const icon = <CalendarIcon />;
  if (!now) {
    return (
      <Tile order={0} className="broad" title={w.title} icon={icon} to="/plan" opens={w.toPlan}>
        <div>
          <p className="txt">{w.rest}</p>
          {next && <p className="sub">{w.restHint(f.long(next.day).split(/[, ]/)[0], [sessionSport(next, t), sessionKind(next, t)].filter(Boolean).join(' '))}</p>}
        </div>
      </Tile>
    );
  }
  const name = sessionSport(now, t);
  return (
    <Tile order={0} className="broad" title={w.title} icon={icon} to={`/plan/sessions/${now.id}`} opens={w.opens(name)}>
      <div>
        <p className="txt">{name}</p>
        <p className="sub">{[sessionKind(now, t), others > 0 && w.more(others), now.state !== 'done' && here.some((session) => session.state === 'done') && w.partly].filter(Boolean).join(' · ')}</p>
      </div>
      <div className="with-sport">
        <SportMark group={now.group} />
        <p className="fig second"><b>{hours((now.activity?.seconds ?? now.minutes * 60))}</b> <small>{t.today.hoursUnit}</small></p>
        {now.state === 'done' && <span className="badge ok"><CheckIcon />{w.done}</span>}
      </div>
    </Tile>
  );
}

/** How ready the person is; as long as nobody knows, the question. */
function Form() {
  const t = useT();
  const w = t.recovery.tile;
  const readiness = useRecovery().data?.readiness;
  return (
    <Tile order={1} className="broad" title={w.title} icon={<HeartIcon />} to="/recovery" opens={w.opens}>
      {readiness && (
        <div>
          <p className="txt">{readiness.level ? t.recovery.short[readiness.level] : w.ask}</p>
          <p className="sub">{readiness.level ? t.recovery.basedOn(readiness.based_on.map((what) => t.recovery.bases[what])) : w.askHint}</p>
        </div>
      )}
    </Tile>
  );
}

function Volume({ data, plan }: { data: Today; plan: Plan | null }) {
  const t = useT();
  const f = useFormat();
  return (
    <Tile order={2} className="broad" title={t.today.volume} icon={<ChartIcon />} to="/history" opens={t.today.toHistory(t.today.volume)}>
      <div className="headline">
        <p className="fig"><b>{hours(data.seconds)}</b> <small>{t.today.hoursUnit}</small></p>
        <p className="sub">{plan ? t.plan.today.planned(hours(plan.week!.minutes_planned * 60)) : data.seconds > 0 ? t.today.volumeReading : t.today.volumeNone}</p>
      </div>
      <Columns
        label={t.today.volume}
        columns={data.days.map((day) => ({
          key: day.start,
          axis: f.weekday(day.start),
          value: day.seconds > 0 ? hours(day.seconds) : undefined,
          now: day.start === data.date,
          words: `${f.long(day.start)}: ${partsInWords(day.parts, t)}`,
          parts: day.parts.map((part) => ({ value: part.seconds, group: part.group })),
        }))}
      />
      <Legend groups={data.days.flatMap((day) => day.parts.map((part) => part.group))} />
    </Tile>
  );
}

function Load({ data }: { data: Today }) {
  const t = useT();
  const f = useFormat();
  const now = data.weeks[data.weeks.length - 1];
  const known = data.weeks.some((week) => week.load !== null);
  return (
    <Tile order={3} className="broad" title={t.today.load} icon={<PulseIcon />} to="/history?span=12w" opens={t.today.toHistory(t.today.load)}>
      {known ? (
        <>
          <div>
            <p className="fig"><b>{f.number(now.load ?? 0)}</b> <small>{t.today.loadReading}</small></p>
            <p className="sub">{t.today.loadHint}</p>
          </div>
          <Columns
            label={t.today.load}
            plot="4.5rem"
            columns={data.weeks.map((week) => ({
              key: week.start,
              axis: String(weekNumber(week.start)),
              now: week === now,
              value: week === now || week.load === null ? undefined : f.number(week.load),
              words: `${t.chart.week(f.range(week.start, week.end))}: ${week.load === null ? t.chart.noLoad : t.chart.load(f.number(week.load))}`,
              parts: [{ value: week.load ?? 0, quiet: week !== now }],
            }))}
          />
        </>
      ) : <p className="sub">{t.today.loadNone}</p>}
    </Tile>
  );
}

function LastSession({ data }: { data: Today }) {
  const t = useT();
  const f = useFormat();
  const { last } = data;
  return (
    <Tile order={4} className="broad" title={t.today.last} icon={<ClockIcon />} to={last ? `/activities/${last.id}` : undefined} opens={last ? t.today.toActivity(kindName(last, t)) : undefined}>
      {last ? (
        <>
          <div>
            <p className="txt">{kindName(last, t)}</p>
            <p className="sub">{f.day(last.started_local)} · {f.clock(last.started_local)}</p>
          </div>
          <div className="with-sport">
            <SportMark group={last.group} />
            <p className="fig second"><b>{duration(last.seconds)}</b>{last.meters !== null && <small>{distance(last.meters, last.group, f)}</small>}</p>
          </div>
        </>
      ) : <p className="txt">{t.today.lastNone}</p>}
    </Tile>
  );
}
