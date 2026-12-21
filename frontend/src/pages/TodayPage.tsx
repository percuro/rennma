import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import type { Today } from '../lib/types';
import { weekNumber } from '../lib/dates';
import { hours } from '../lib/training';
import { useFormat } from '../hooks/useFormat';
import { useGarmin } from '../hooks/useGarmin';
import { useSession } from '../hooks/useSession';
import { useToday } from '../hooks/useTraining';
import { useT } from '../i18n';
import { Columns, Legend } from '../components/Columns';
import { GarminNotice, SyncLine } from '../components/GarminState';
import { ChevronRightIcon } from '../components/Icons';
import { queryState } from '../components/queryState';
import { ActivityLine } from '../components/Sport';
import { partsInWords } from '../components/chart-words';

/** The running week: how much was trained, how it compares with the weeks before, the last session. */
export function TodayPage() {
  const t = useT();
  const f = useFormat();
  const me = useSession();
  const garmin = useGarmin();
  const today = useToday();
  const day = today.data?.date ?? me.today;
  // Nothing connected and nothing here: the card that explains the key is the whole page
  const empty = garmin.data?.state === 'none' && garmin.data.activities === 0;
  return (
    <>
      <div className="page-head">
        <p className="kicker">{t.today.weekNumber(weekNumber(day))}</p>
        <h1 data-title={t.today.title}>{f.long(day)}</h1>
      </div>
      <GarminNotice />
      {!empty && (
        <>
          <SyncLine />
          {queryState([today], !!today.data)}
          {today.data && (
            <div className="mosaic">
              <Volume data={today.data} />
              <Load data={today.data} />
              <LastSession data={today.data} />
            </div>
          )}
        </>
      )}
    </>
  );
}

function PaneHead({ children }: { children: ReactNode }) {
  return <Link className="pane-head" to="/history" viewTransition><h2>{children}</h2><ChevronRightIcon /></Link>;
}

function Volume({ data }: { data: Today }) {
  const t = useT();
  const f = useFormat();
  return (
    <section className="card pane wide">
      <PaneHead>{t.today.volume}</PaneHead>
      <p className="reading"><b className="figure">{hours(data.seconds)}</b><span>{data.seconds > 0 ? t.today.volumeReading : t.today.volumeNone}</span></p>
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
    </section>
  );
}

function Load({ data }: { data: Today }) {
  const t = useT();
  const f = useFormat();
  const now = data.weeks[data.weeks.length - 1];
  if (data.weeks.every((week) => week.load === null)) {
    return <section className="card pane"><PaneHead>{t.today.load}</PaneHead><p className="foot">{t.today.loadNone}</p></section>;
  }
  return (
    <section className="card pane">
      <PaneHead>{t.today.load}</PaneHead>
      <p className="reading"><b className="figure">{f.number(now.load ?? 0)}</b><span>{t.today.loadReading}</span></p>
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
      <p className="foot">{t.today.loadHint}</p>
    </section>
  );
}

function LastSession({ data }: { data: Today }) {
  const t = useT();
  return (
    <section className="card pane full">
      <PaneHead>{t.today.last}</PaneHead>
      {data.last ? <ul className="list"><ActivityLine activity={data.last} /></ul> : <p className="foot">{t.today.lastNone}</p>}
    </section>
  );
}
