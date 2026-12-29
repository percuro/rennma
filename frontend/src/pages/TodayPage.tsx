import { lazy, Suspense } from 'react';
import type { Plan, Today } from '../lib/types';
import { loadChunk } from '../app/lazy';
import { weekNumber } from '../lib/dates';
import { distance, duration, hours, kindName } from '../lib/training';
import { useFormat } from '../hooks/useFormat';
import { useGarmin } from '../hooks/useGarmin';
import { useOpenSheet } from '../hooks/useOpenSheet';
import { usePlan } from '../hooks/usePlan';
import { useSession } from '../hooks/useSession';
import { useToday } from '../hooks/useTraining';
import { useT } from '../i18n';
import { Columns, Legend } from '../components/Columns';
import { GoalCard } from '../components/GoalCard';
import { SyncLine } from '../components/GarminState';
import { ChartIcon, ClockIcon, PulseIcon } from '../components/Icons';
import { queryState } from '../components/queryState';
import { SportMark } from '../components/Sport';
import { Tile } from '../components/Tile';
import { partsInWords } from '../components/chart-words';
import { BalanceOfTheDay } from './today/Balance';

// Seen now and then, not needed at the start: chunks of their own
const GarminNotice = lazy(() => loadChunk(() => import('../components/GarminNotice')).then((m) => ({ default: m.GarminNotice })));
const PauseCard = lazy(() => loadChunk(() => import('./today/Gaps')).then((m) => ({ default: m.PauseCard })));
const EntrySheet = lazy(() => loadChunk(() => import('../components/EntryForm')).then((m) => ({ default: m.EntrySheet })));

/** What today's training is, then how the day looks, the goal and the running week. Without a plan, the last session. */
export function TodayPage() {
  const t = useT();
  const f = useFormat();
  const me = useSession();
  const garmin = useGarmin();
  const today = useToday();
  const plan = usePlan();
  const [open, show] = useOpenSheet();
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
      {garmin.data && (garmin.data.state !== 'ok' || garmin.data.expires_soon) && <Suspense fallback={null}><GarminNotice /></Suspense>}
      {plan.data?.pause && <Suspense fallback={null}><PauseCard plan={plan.data} pause={plan.data.pause} /></Suspense>}
      {(!empty || planned) && <BalanceOfTheDay plan={planned} show={show} />}
      {plan.data && <GoalCard plan={plan.data} second={empty} />}
      {!empty && <SyncLine />}
      {!empty && queryState([today], !!today.data)}
      {today.data && !empty && (
        <div className="tiles">
          <Volume data={today.data} plan={planned} />
          <Load data={today.data} />
          {!planned && <LastSession data={today.data} />}
        </div>
      )}
      {open && <Suspense fallback={null}><EntrySheet key={open} name={open} onClose={() => show(null)} /></Suspense>}
    </>
  );
}

function Volume({ data, plan }: { data: Today; plan: Plan | null }) {
  const t = useT();
  const f = useFormat();
  return (
    <Tile order={0} className="broad" title={t.today.volume} icon={<ChartIcon />} to="/history" opens={t.today.toHistory(t.today.volume)}>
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
  const { load } = data;
  return (
    <Tile order={1} className="broad" title={t.today.load} icon={<PulseIcon />} to="/recovery/dna" opens={t.today.toLoad}>
      {load ? (
        <>
          <div>
            {/* The word first: the number alone says nothing to anybody who does not know their own */}
            {load.trend && load.usual !== null ? (
              <><p className="txt">{t.today.loads[load.trend]}</p><p className="sub">{t.today.loadWeek(f.number(load.week), f.number(load.usual))}</p></>
            ) : (
              <><p className="fig"><b>{f.number(load.week)}</b> <small>{t.today.loadReading}</small></p><p className="sub">{t.today.loadFew}</p></>
            )}
          </div>
          <Columns
            label={t.today.loadWeeks}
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
    <Tile order={2} className="broad" title={t.today.last} icon={<ClockIcon />} to={last ? `/activities/${last.id}` : undefined} opens={last ? t.today.toActivity(kindName(last, t)) : undefined}>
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
