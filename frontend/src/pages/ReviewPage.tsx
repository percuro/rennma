import type { CSSProperties } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import type { Review } from '../lib/types';
import { addDays, mondayOf, validDay, weekNumber } from '../lib/dates';
import { hours } from '../lib/training';
import { useFormat } from '../hooks/useFormat';
import { useReview } from '../hooks/usePlan';
import { useSession } from '../hooks/useSession';
import { useT } from '../i18n';
import { Columns } from '../components/Columns';
import { ChevronLeftIcon, ChevronRightIcon, InfoIcon } from '../components/Icons';
import { queryState } from '../components/queryState';
import { seriesStyle } from '../components/series';
import { SportMark } from '../components/Sport';

/** Minutes as hours: 90 → "1:30" */
const h = (minutes: number) => hours(minutes * 60);

/** A week looked back on: what was planned, what was done, and how hard it was. */
export function ReviewPage() {
  const t = useT();
  const f = useFormat();
  const me = useSession();
  const [params] = useSearchParams();
  const now = mondayOf(me.today);
  const asked = validDay(params.get('week'));
  // Weeks ahead have nothing to look back on
  const start = asked && mondayOf(asked) < now ? mondayOf(asked) : now;
  const review = useReview(start === now ? undefined : start);
  const to = (week: string) => (week === now ? '/plan/review' : `/plan/review?week=${week}`);
  const r = t.plan.review;
  return (
    <>
      <Link className="back" to={start === now ? '/plan' : `/plan?week=${start}`} viewTransition><ChevronLeftIcon />{t.plan.session.back}</Link>
      <div className="page-head plan-head">
        <div>
          <h1>{r.title}</h1>
          <p className="subtle">{t.plan.calendarWeek(weekNumber(start))} · {f.range(start, addDays(start, 6))}</p>
        </div>
        <div className="button-row">
          {review.data?.earlier === false
            ? <button type="button" className="button icon" aria-label={t.plan.previous} disabled><ChevronLeftIcon /></button>
            : <Link className="button icon" to={to(addDays(start, -7))} aria-label={t.plan.previous} replace><ChevronLeftIcon /></Link>}
          {start === now
            ? <button type="button" className="button icon" aria-label={t.plan.next} disabled><ChevronRightIcon /></button>
            : <Link className="button icon" to={to(addDays(start, 7))} aria-label={t.plan.next} replace><ChevronRightIcon /></Link>}
        </div>
      </div>
      {queryState([review], !!review.data)}
      {review.data && <Week key={review.data.start} review={review.data} />}
    </>
  );
}

function Week({ review }: { review: Review }) {
  const r = useT().plan.review;
  const { done, planned } = review;
  if (!planned && done.activities === 0) {
    return (
      <>
        <p className="subtle">{r.nothing}</p>
        {review.weeks.some((week) => week.done > 0) && <div className="mosaic"><Weeks review={review} /></div>}
      </>
    );
  }
  const notes = review.notes.map((note) => r.notes[note]).filter(Boolean);
  return (
    <>
      <Verdict review={review} />
      <Figures review={review} />
      {notes.length > 0 && <div className="notice info"><InfoIcon /><div>{notes.map((note) => <p key={note}>{note}</p>)}</div></div>}
      <div className="mosaic">
        <Groups review={review} />
        <Zones review={review} />
        <Weeks review={review} />
      </div>
    </>
  );
}

/** The sentence first, the hours beside it, and how far they reach. */
function Verdict({ review }: { review: Review }) {
  const t = useT();
  const r = t.plan.review;
  const { verdict, planned, done } = review;
  const reach = Math.max(planned?.minutes ?? 0, done.minutes, 1);
  const apart = planned ? h(Math.abs(done.minutes - planned.minutes)) : '';
  return (
    <section className="card feature goal" aria-label={r.verdict}>
      <div>
        <h2>{r.verdicts[verdict].name}</h2>
        <p className="when">{verdict === 'running' && planned?.minutes_so_far ? r.soFar(h(planned.minutes_so_far)) : r.verdicts[verdict].text(apart)}</p>
      </div>
      <p className="countdown"><span className="sr-only">{r.done}: </span><b>{h(done.minutes)}</b> <span>{planned ? r.ofHours(h(planned.minutes)) : t.today.hoursUnit}</span></p>
      {planned && (
        <div className="phase">
          <div className="reach planned" aria-hidden="true" style={{ '--done': `${(done.minutes / reach) * 100}%`, '--planned': `${(planned.minutes / reach) * 100}%` } as CSSProperties}><i /></div>
        </div>
      )}
    </section>
  );
}

function Figures({ review }: { review: Review }) {
  const f = useFormat();
  const r = useT().plan.review;
  const { planned, done } = review;
  return (
    <dl className="stats three">
      <div className="stat">
        <dt className="label">{r.sessions}</dt>
        <dd className="value">{planned && done.sessions !== null ? <>{done.sessions} <small>{r.of(planned.sessions)}</small></> : done.activities}</dd>
        {!!done.extra && <dd className="sub">{r.extra(done.extra)}</dd>}
      </div>
      {planned && done.hard !== null && (
        <div className="stat">
          <dt className="label">{r.hard}</dt>
          <dd className="value">{done.hard} <small>{r.of(planned.hard)}</small></dd>
        </div>
      )}
      <div className="stat">
        <dt className="label">{r.load}</dt>
        <dd className="value">{done.load === null ? '–' : f.number(done.load)}</dd>
        <dd className="sub">{r.loadUnit}</dd>
      </div>
    </dl>
  );
}

/** Dashed is what was planned, filled what was done; in the legend of both charts. */
function PlannedDone() {
  const r = useT().plan.review;
  return <ul className="legend"><li><i className="done" />{r.done}</li><li><i className="planned" />{r.planned}</li></ul>;
}

function Groups({ review }: { review: Review }) {
  const t = useT();
  const r = t.plan.review;
  const { groups, planned: plan } = review;
  const reach = Math.max(1, ...groups.flatMap((entry) => [entry.planned, entry.done]));
  return (
    <section className="card pane">
      <div className="pane-head"><h2>{r.bySport}</h2></div>
      <ul className="list versus">
        {groups.map(({ group, planned, done }) => (
          <li key={group}>
            <SportMark group={group} />
            <span className="title">{t.sports.groups[group]}</span>
            <span className="tail">{!plan ? t.chart.hours(h(done)) : planned ? r.doneOf(h(done), h(planned)) : r.notPlanned(h(done))}</span>
            <span className={planned ? 'reach planned' : 'reach'} aria-hidden="true" style={{ '--done': `${(done / reach) * 100}%`, '--planned': `${(planned / reach) * 100}%`, ...seriesStyle(group) } as CSSProperties}>
              <i className={group === 'other' ? 'other' : undefined} />
            </span>
          </li>
        ))}
      </ul>
      {plan && <PlannedDone />}
    </section>
  );
}

const LEVELS = [['low', 30], ['mid', 65], ['high', 100]] as const;
const tone = (value: number) => ({ '--tone': `${value}%` }) as CSSProperties;

/** Shares of the time side by side, the times themselves below. */
function Zones({ review }: { review: Review }) {
  const t = useT();
  const r = t.plan.review;
  const { done, planned } = review;
  const rows = [
    ...(planned ? [{ name: r.planned, zones: planned.zones }] : []),
    ...(done.zones ? [{ name: r.done, zones: done.zones }] : []),
  ].filter(({ zones }) => zones.low + zones.mid + zones.high > 0);
  return (
    <section className="card pane">
      <div className="pane-head"><h2>{r.howHard}</h2></div>
      {rows.length > 0 && (
        <>
          <div className="shares" aria-hidden="true">
            {rows.map(({ name, zones }) => (
              <div key={name}>
                <span>{name}</span>
                <div className="zones">{LEVELS.map(([level, strength]) => zones[level] > 0 && <i key={level} style={{ '--v': zones[level], ...tone(strength) } as CSSProperties} title={`${t.plan.session.zones[level]}: ${t.chart.hours(h(zones[level]))}`} />)}</div>
              </div>
            ))}
          </div>
          <table className="zone-table">
            <thead><tr><td />{rows.map(({ name }) => <th key={name} scope="col" className="num">{name}</th>)}</tr></thead>
            <tbody>
              {LEVELS.map(([level, strength]) => (
                <tr key={level}>
                  <th scope="row"><i className="key" style={tone(strength)} />{t.plan.session.zones[level]}</th>
                  {rows.map(({ name, zones }) => <td key={name} className="num">{h(zones[level])}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
      <p className="foot">{done.zones || !done.activities ? r.zonesHint : r.noZones}</p>
    </section>
  );
}

function Weeks({ review }: { review: Review }) {
  const t = useT();
  const f = useFormat();
  const r = t.plan.review;
  return (
    <section className="card pane">
      <div className="pane-head"><h2>{r.weeks}</h2></div>
      <Columns
        label={r.weeks}
        columns={review.weeks.map(({ start, planned, done }) => ({
          key: start,
          axis: String(weekNumber(start)),
          now: start === review.start,
          value: start === review.start ? h(done) : undefined,
          target: planned ?? undefined,
          words: `${t.chart.week(f.range(start, addDays(start, 6)))}: ${planned === null ? t.chart.hours(h(done)) : r.doneOf(h(done), h(planned))}`,
          parts: [{ value: done, quiet: start !== review.start }],
        }))}
      />
      {review.weeks.some((week) => week.planned !== null) && <PlannedDone />}
    </section>
  );
}
