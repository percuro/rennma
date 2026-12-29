import { useState, type CSSProperties } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import type { Dna, DnaSpan, Rung } from '../lib/types';
import { standing, summary, weeksOf, type DnaWeek } from '../lib/dna';
import { addDays, weekNumber } from '../lib/dates';
import { hours } from '../lib/training';
import { useFormat } from '../hooks/useFormat';
import { useDna } from '../hooks/useRecovery';
import { useWide } from '../hooks/useWide';
import { useT } from '../i18n';
import { Legend } from '../components/Columns';
import { GarminNotice } from '../components/GarminNotice';
import { Helix } from '../components/Helix';
import { ChevronLeftIcon, ChevronRightIcon } from '../components/Icons';
import { queryState } from '../components/queryState';

const SPANS: DnaSpan[] = ['4w', '12w'];

/** Load and recovery as two strands, a rung for every day. */
export function DnaPage() {
  const t = useT();
  const d = t.recovery.dna;
  const [params, setParams] = useSearchParams();
  const span: DnaSpan = params.get('span') === '12w' ? '12w' : '4w';
  const dna = useDna(span);
  const { data } = dna;
  const known = data?.days.some((rung) => rung.load !== null || rung.hrv_place !== null);
  return (
    <>
      <Link className="back" to="/recovery" viewTransition><ChevronLeftIcon />{t.recovery.title}</Link>
      <div className="page-head"><div><h1>{d.title}</h1><p className="subtle">{d.what}</p></div></div>
      <div className="chips spans" role="group" aria-label={t.history.span}>
        {SPANS.map((key) => <button key={key} type="button" className="chip" aria-pressed={key === span} onClick={() => setParams(key === '4w' ? {} : { span: key }, { replace: true })}>{t.history.spans[key]}</button>)}
      </div>
      {queryState([dna], !!data)}
      {data && (known ? <Strands key={data.span} data={data} /> : <><p className="subtle">{d.nothing}</p><GarminNotice /></>)}
    </>
  );
}

function Strands({ data }: { data: Dna }) {
  const t = useT();
  const f = useFormat();
  const d = t.recovery.dna;
  const upright = !useWide();
  const { days } = data;
  // Twelve columns: the numbers alone, one line says what they are
  const brief = !upright && data.span === '12w';
  const [selected, setSelected] = useState(days.length - 1);
  const weeks = weeksOf(days);
  const said = summary(days);
  const groups = new Set(days.flatMap((rung) => rung.group ?? []));
  const rung = days[selected];
  return (
    <>
      <section className="card pane dna-pane">
        <div>
          <p className="txt">{[said.load && d.loads[said.load], said.recovery ? d.recoveries[said.recovery] : d.noRecovery].filter(Boolean).join(' ')}</p>
          {said.week !== null && <p className="subtle small">{said.usual === null ? d.week(f.number(said.week)) : d.weekUsual(f.number(said.week), f.number(said.usual))}</p>}
        </div>
        <div className={upright ? 'dna' : 'dna across'} style={{ '--days': days.length } as CSSProperties}>
          <Helix days={days} upright={upright} selected={selected} onSelect={setSelected} label={d.pick} words={f.long(rung.day)} />
          {brief && <p className="subtle small">{d.weekly}</p>}
          <ol className={brief ? 'brief' : undefined}>{weeks.map((week) => <Week key={week.start} week={week} count={days.length} upright={upright} brief={brief} now={week === weeks.at(-1)} />)}</ol>
        </div>
      </section>
      <Day rung={rung} earlier={selected > 0 ? () => setSelected(selected - 1) : undefined} later={selected < days.length - 1 ? () => setSelected(selected + 1) : undefined} />
      <section className="card dna-key">
        <h2>{d.howTo}</h2>
        <ul>
          <li><i className="bead" />{d.keyLoad}</li>
          <li><i className="bead ink" />{d.keyRecovery}</li>
          <li><i className="bead hollow" />{d.keyHollow}</li>
          <li><i className="bar" />{d.keySleep}</li>
        </ul>
        <Legend groups={groups} />
        <p className="subtle small">{d.keyTrend}</p>
        <p className="subtle small">{d.keyTwist}</p>
      </section>
      <details className="card numbers">
        <summary>{t.history.asTable}</summary>
        <div className="table-wrap">
          <table>
            <thead><tr><th scope="col">{d.day}</th><th scope="col" className="num">{d.load}</th><th scope="col" className="num">{t.recovery.hrv}</th><th scope="col" className="num">{t.recovery.sleep}</th></tr></thead>
            <tbody>
              {[...days].reverse().map((entry) => (
                <tr key={entry.day}>
                  <td>{f.short(entry.day)}</td>
                  <td className="num">{entry.load ?? '–'}</td>
                  <td className="num">{entry.hrv ?? '–'}</td>
                  <td className="num">{entry.sleep_seconds === null ? '–' : hours(entry.sleep_seconds)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </>
  );
}

function Week({ week, count, upright, brief, now }: { week: DnaWeek; count: number; upright: boolean; brief: boolean; now: boolean }) {
  const t = useT();
  const f = useFormat();
  const d = t.recovery.dna;
  const { from, days, load, place } = week;
  const where = upright ? { gridRow: `${count - from - days.length + 1} / span ${days.length}` } : { gridColumn: `${from + 1} / span ${days.length}` };
  // A few days at the edge have no room for words, and their sum would look like a light week
  if (days.length < 3 && !now) return <li style={where} />;
  return (
    <li style={where} className={now ? (days.length < 4 ? 'now tight' : 'now') : undefined}>
      <span className="name"><b>{t.chart.weekAxis(weekNumber(week.start))}</b><span className="sr-only">, {f.range(week.start, addDays(week.start, 6))}: </span></span>
      {(days.length === 7 || (now && days.length > 1)) && (
        <span className="sums">
          <span><b>{load === null ? '–' : f.number(load)}</b> <small className={brief ? 'sr-only' : undefined}>{d.load}</small></span>
          <small>{brief && place === null ? '–' : place === null ? d.noHrv : <><span className={brief ? 'sr-only' : undefined}>{t.recovery.hrv} </span>{d.places[standing(place)]}</>}</small>
        </span>
      )}
    </li>
  );
}

/** The day that is picked: it stays in sight while the strands scroll. */
function Day({ rung, earlier, later }: { rung: Rung; earlier?: () => void; later?: () => void }) {
  const t = useT();
  const f = useFormat();
  const r = t.recovery;
  const d = r.dna;
  return (
    <section className="card dna-day" aria-label={d.picked}>
      <div className="button-row">
        <button type="button" className="button icon" aria-label={d.earlier} onClick={earlier} disabled={!earlier}><ChevronLeftIcon /></button>
        <h2 aria-live="polite">{f.long(rung.day)}</h2>
        <button type="button" className="button icon" aria-label={d.later} onClick={later} disabled={!later}><ChevronRightIcon /></button>
      </div>
      <dl aria-live="polite">
        <div>
          <dt>{d.load}</dt>
          <dd><b>{rung.load === null ? '–' : f.number(rung.load)}</b> <span>{rung.group ? `${t.sports.groups[rung.group]} ${t.chart.hours(hours(rung.minutes * 60))}` : rung.load === null ? r.noData : d.rest}</span></dd>
        </div>
        <div>
          <dt>{r.hrv}</dt>
          <dd><b>{rung.hrv === null ? '–' : `${rung.hrv} ms`}</b> <span>{rung.hrv === null ? r.noData : rung.hrv_place === null ? d.noRange : d.week7[standing(rung.hrv_place)]}</span></dd>
        </div>
        <div>
          <dt>{r.sleep}</dt>
          <dd><b>{rung.sleep_seconds === null ? '–' : t.chart.hours(hours(rung.sleep_seconds))}</b> <span>{rung.sleep_seconds === null ? r.noData : rung.sleep_score !== null && r.score(rung.sleep_score)}</span></dd>
        </div>
      </dl>
    </section>
  );
}
