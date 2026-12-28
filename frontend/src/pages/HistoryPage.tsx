import { Suspense } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import type { Bucket, History, Span } from '../lib/types';
import { errorText } from '../lib/api';
import { GALAXY_PATH } from '../lib/galaxyAddress';
import { weekNumber } from '../lib/dates';
import { distance, hours } from '../lib/training';
import { useFormat } from '../hooks/useFormat';
import { useSession } from '../hooks/useSession';
import { useActivities } from '../hooks/useActivities';
import { useHistory, useWorkouts } from '../hooks/useTraining';
import { useT } from '../i18n';
import { Columns, Legend } from '../components/Columns';
import { partsInWords } from '../components/chart-words';
import { GarminNotice } from '../components/GarminNotice';
import { SyncLine } from '../components/GarminState';
import { queryState } from '../components/queryState';
import { ChevronRightIcon } from '../components/Icons';
import { ActivityLine, SportMark } from '../components/Sport';
import { MiniSky } from '../galaxy/lazyMini';
import '../styles/galaxy.css';

const SPANS: Span[] = ['4w', '12w', 'year'];

export function HistoryPage() {
  const t = useT();
  const [params, setParams] = useSearchParams();
  const span = SPANS.find((entry) => entry === params.get('span')) ?? '4w';
  const history = useHistory(span);
  const workouts = useWorkouts().data?.workouts;
  return (
    <>
      <div className="page-head"><h1>{t.history.title}</h1></div>
      <GarminNotice />
      <SyncLine />
      <div className="chips spans" role="group" aria-label={t.history.span}>
        {SPANS.map((entry) => (
          <button key={entry} type="button" className="chip" aria-pressed={entry === span}
            onClick={() => setParams(entry === '4w' ? {} : { span: entry }, { replace: true })}>
            {t.history.spans[entry]}
          </button>
        ))}
      </div>
      {queryState([history], !!history.data)}
      {history.data && (history.data.count > 0 ? <Summary data={history.data} /> : <p className="subtle">{t.history.none}</p>)}
      {/* There as soon as the sums are; its stars rise when all the years have come */}
      {history.data && (history.data.count > 0 || !!workouts?.length) && (
        <Link className="sky-link" to={GALAXY_PATH}>
          <Suspense><MiniSky /></Suspense>
          <span><span><strong>{t.galaxy.title}</strong> <small>{t.galaxy.enter}</small></span><ChevronRightIcon /></span>
        </Link>
      )}
      <Activities />
    </>
  );
}

function Summary({ data }: { data: History }) {
  const t = useT();
  const f = useFormat();
  const me = useSession();
  const h = t.history;
  const month = data.unit === 'month';
  const isNow = (bucket: Bucket) => bucket.start <= me.today && me.today <= bucket.end;
  const name = (bucket: Bucket) => (month ? f.month(bucket.start) : t.chart.week(f.range(bucket.start, bucket.end)));
  const few = data.buckets.length <= 6;
  return (
    <>
      <dl className="stats">
        <div className="stat hero"><dt className="label">{h.time}</dt><dd className="value">{t.chart.hours(hours(data.seconds))}</dd></div>
        <div className="stat"><dt className="label">{h.distance}</dt><dd className="value">{distance(data.meters, 'other', f)}</dd></div>
        <div className="stat"><dt className="label">{h.count}</dt><dd className="value">{f.number(data.count)}</dd></div>
      </dl>
      <div className="mosaic">
        <section className="card pane wide">
          <div className="pane-head"><h2>{month ? h.perMonth : h.perWeek}</h2></div>
          <Columns
            label={month ? h.perMonth : h.perWeek}
            plot="7.5rem"
            columns={data.buckets.map((bucket) => ({
              key: bucket.start,
              axis: month ? f.monthShort(bucket.start).slice(0, 1) : few ? t.chart.weekAxis(weekNumber(bucket.start)) : String(weekNumber(bucket.start)),
              axisRest: month ? f.monthShort(bucket.start).slice(1) : undefined,
              // Twelve numbers do not fit side by side on a phone: they are in the table below
              value: few && bucket.seconds > 0 ? hours(bucket.seconds) : undefined,
              now: isNow(bucket),
              words: `${name(bucket)}: ${partsInWords(bucket.parts, t)}`,
              parts: bucket.parts.map((part) => ({ value: part.seconds, group: part.group })),
            }))}
          />
          <Legend groups={data.groups.map((entry) => entry.group)} />
          {!few && (
            <details className="numbers">
              <summary>{h.asTable}</summary>
              <div className="table-wrap">
                <table>
                  <thead><tr><th scope="col">{month ? h.month : h.week}</th><th scope="col" className="num">{h.time}</th></tr></thead>
                  <tbody>
                    {[...data.buckets].reverse().map((bucket) => (
                      <tr key={bucket.start}>
                        <td>{month ? f.month(bucket.start) : f.range(bucket.start, bucket.end)}</td>
                        <td className="num">{hours(bucket.seconds)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          )}
        </section>
        <section className="card pane">
          <div className="pane-head"><h2>{h.byGroup}</h2></div>
          <ul className="list">
            {data.groups.map((entry) => (
              <li key={entry.group} className="row">
                <SportMark group={entry.group} />
                <span className="main">
                  <span className="title">{t.sports.groups[entry.group]}</span>
                  <div className="meta">
                    {h.sessions(entry.count)}
                    {entry.meters > 0 && ` · ${distance(entry.meters, entry.group, f)}`}
                  </div>
                </span>
                <span className="tail">{t.chart.hours(hours(entry.seconds))}</span>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </>
  );
}

/** Everything there is, newest first; older pages on request. */
function Activities() {
  const t = useT();
  const list = useActivities();
  const rows = list.data?.pages.flatMap((page) => page.activities) ?? [];
  return (
    <section>
      <h2 className="label">{t.history.activities}</h2>
      {list.isFetchNextPageError ? null : queryState([list], !!list.data)}
      {list.data && rows.length === 0 && <p className="subtle">{t.history.noActivities}</p>}
      {rows.length > 0 && <ul className="group">{rows.map((activity) => <ActivityLine key={activity.id} activity={activity} />)}</ul>}
      {list.isFetchNextPageError && <p className="error" role="alert">{errorText(list.error)}</p>}
      {list.hasNextPage && (
        <div className="button-row">
          <button type="button" className="button" onClick={() => void list.fetchNextPage()} disabled={list.isFetchingNextPage}>{t.history.more}</button>
        </div>
      )}
    </section>
  );
}
