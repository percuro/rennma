import { useState, type CSSProperties } from 'react';
import { Link, Navigate, useLocation, useParams } from 'react-router-dom';
import type { Activity } from '../lib/types';
import type { Format } from '../lib/format';
import { GALAXY_PATH } from '../lib/galaxyAddress';
import { distance, duration, kindName, speed } from '../lib/training';
import { useFormat } from '../hooks/useFormat';
import { useActivity } from '../hooks/useTraining';
import { useT, type Messages } from '../i18n';
import { Exertion } from '../components/Exertion';
import { ChevronLeftIcon } from '../components/Icons';
import { queryState } from '../components/queryState';
import { SportMark } from '../components/Sport';

export function ActivityPage() {
  const id = Number(useParams().id);
  if (!Number.isSafeInteger(id) || id <= 0) return <Navigate to="/history" replace />;
  return <Detail id={id} />;
}

function Detail({ id }: { id: number }) {
  const t = useT();
  const activity = useActivity(id);
  const { state } = useLocation() as { state: { from?: string } | null };
  const from = state?.from ?? '/history';
  return (
    <>
      <Link className="back" to={from} viewTransition><ChevronLeftIcon />{from === '/' ? t.nav.today : from.startsWith(GALAXY_PATH) ? t.galaxy.title : t.nav.history}</Link>
      {queryState([activity], !!activity.data)}
      {activity.data && <Session activity={activity.data} />}
    </>
  );
}

/** What Garmin measured, in the order one asks for it; what it did not measure is left out here. */
function readings(activity: Activity, t: Messages, f: Format): [string, string][] {
  const a = t.activity;
  const fast = speed(activity, f);
  const all: [string, string | null][] = [
    [a.duration, duration(activity.seconds)],
    // Only worth a word when there were breaks
    [a.moving, activity.moving_seconds !== null && activity.seconds - activity.moving_seconds >= 60 ? duration(activity.moving_seconds) : null],
    [a.distance, activity.meters === null ? null : distance(activity.meters, activity.group, f)],
    [fast?.label === 'speed' ? a.speed : a.pace, fast?.value ?? null],
    [a.climb, activity.climb_meters === null ? null : `${f.number(Math.round(activity.climb_meters))} m`],
    [a.heartRate, activity.heart_rate === null ? null : f.number(activity.heart_rate)],
    [a.maxHeartRate, activity.max_heart_rate === null ? null : f.number(activity.max_heart_rate)],
    [a.load, activity.load === null ? null : f.number(Math.round(activity.load))],
    [a.power, activity.power === null ? null : `${f.number(activity.power)} W`],
    [a.normalizedPower, activity.normalized_power === null ? null : `${f.number(activity.normalized_power)} W`],
    [a.sets, activity.sets === null ? null : f.number(activity.sets)],
    [a.reps, activity.reps === null ? null : f.number(activity.reps)],
    [t.balance.exertion.title, activity.exertion === null ? null : t.balance.exertion.of(activity.exertion)],
  ];
  return all.filter((entry): entry is [string, string] => entry[1] !== null);
}

/** What one would expect here and Garmin does not have: older sessions often come without. */
function missing(activity: Activity, t: Messages): string[] {
  const a = t.activity;
  return [
    ['swim', 'bike', 'run'].includes(activity.group) && activity.meters === null && a.distance,
    activity.heart_rate === null && a.heartRate,
    activity.load === null && a.load,
    activity.group === 'bike' && activity.power === null && a.power,
  ].filter((entry): entry is string => !!entry);
}

function Session({ activity }: { activity: Activity }) {
  const t = useT();
  const f = useFormat();
  const lacking = missing(activity, t);
  return (
    <>
      <div className="page-head with-mark">
        <SportMark group={activity.group} />
        <div>
          <h1>{kindName(activity, t)}</h1>
          <p className="subtle">{f.longYear(activity.started_local)} · {f.clock(activity.started_local)} · {t.activity.fromGarmin}</p>
        </div>
      </div>
      <dl className="stats">
        {readings(activity, t, f).map(([label, value]) => (
          <div key={label} className="stat"><dt className="label">{label}</dt><dd className="value">{value}</dd></div>
        ))}
      </dl>
      {lacking.length > 0 && <p className="subtle small">{t.activity.missing(lacking.join(', '))}</p>}
      <Felt activity={activity} />
      <section className="card pane">
        <div className="pane-head"><h2>{t.activity.zones}</h2></div>
        {activity.zones ? <Zones zones={activity.zones} /> : <p className="foot">{t.activity.noZones}</p>}
      </section>
    </>
  );
}

/** The own impression of a session: said once, changed whenever it was wrong. */
function Felt({ activity }: { activity: Activity }) {
  const e = useT().balance.exertion;
  const change = useT().balance.change;
  const [open, setOpen] = useState(false);
  if (!open) return <p><button type="button" className="button small" onClick={() => setOpen(true)}>{activity.exertion === null ? e.rate : `${e.title}: ${change}`}</button></p>;
  return (
    <section className="card pane">
      <Exertion id={activity.id} value={activity.exertion} onDone={() => setOpen(false)} />
      <p className="subtle small">{e.hint}</p>
    </section>
  );
}

/** One hue from light to dark: the harder, the stronger */
const TONES = [30, 48, 65, 82, 100];
const tone = (index: number) => ({ '--tone': `${TONES[index]}%` });

function Zones({ zones }: { zones: number[] }) {
  const t = useT();
  return (
    <>
      <div className="zones" aria-hidden="true">
        {zones.map((seconds, index) =>
          seconds > 0 && <i key={index} style={{ '--v': seconds, ...tone(index) } as CSSProperties} title={`${t.activity.zone(index + 1)}: ${duration(seconds)}`} />)}
      </div>
      <ul className="list zone-list">
        {zones.map((seconds, index) => (
          <li key={index} className="row">
            <i className="key" style={tone(index) as CSSProperties} />
            <span className="main"><span className="title">{t.activity.zone(index + 1)}</span></span>
            <span className="tail">{duration(seconds)}</span>
          </li>
        ))}
      </ul>
    </>
  );
}
