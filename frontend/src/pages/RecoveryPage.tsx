import { type CSSProperties, type ReactNode } from 'react';
import { Link } from 'react-router-dom';
import type { DayValues, Recovery } from '../lib/types';
import { errorText } from '../lib/api';
import { sessionName } from '../lib/plan';
import { hours } from '../lib/training';
import { useFormat } from '../hooks/useFormat';
import { useGarmin } from '../hooks/useGarmin';
import { useFeeling, useRecovery } from '../hooks/useRecovery';
import { useT } from '../i18n';
import { Columns } from '../components/Columns';
import { GarminNotice, SyncLine } from '../components/GarminState';
import { BoltIcon, HeartIcon, MoonIcon, PulseIcon } from '../components/Icons';
import { DnaIcon } from '../components/DnaIcon';
import { SettingRow } from '../components/SettingRow';
import { queryState } from '../components/queryState';
import { Spark } from '../components/Spark';
import { Tile } from '../components/Tile';

/** How ready the person is today and what that rests on; beside it, what the watch measured. */
export function RecoveryPage() {
  const t = useT();
  const recovery = useRecovery();
  const garmin = useGarmin();
  const { data } = recovery;
  return (
    <>
      <div className="page-head"><h1>{t.recovery.title}</h1></div>
      {queryState([recovery], !!data)}
      {data && <Readiness data={data} />}
      <GarminNotice />
      {garmin.data && garmin.data.state !== 'none' && <SyncLine />}
      {data && (garmin.data?.state !== 'none' || data.days.some((day) => day.sleep_seconds ?? day.hrv ?? day.resting_heart_rate)) && (
        <div className="tiles">
          <Sleep days={data.days} />
          <Hrv data={data} />
          <Resting days={data.days} />
          <Battery days={data.days} />
        </div>
      )}
      {data && (
        <ul className="group more">
          <SettingRow icon={<DnaIcon />} title={t.recovery.dna.title} value={t.recovery.dna.what} to="/recovery/dna" />
        </ul>
      )}
    </>
  );
}

function Readiness({ data }: { data: Recovery }) {
  const t = useT();
  const r = t.recovery;
  const feeling = useFeeling();
  const { level, based_on: basedOn, feeling: felt } = data.readiness;
  return (
    <section className="card pane readiness" aria-labelledby="readiness">
      <h2 id="readiness" className="tile-head">{r.readiness}</h2>
      <div>
        <p className="txt">{level ? r.levels[level] : r.unknown}</p>
        <p className="subtle">{basedOn.length > 0 ? r.basedOn(basedOn.map((what) => r.bases[what])) : r.unknownHint}</p>
      </div>
      <div role="group" aria-label={r.feel}>
        <p className="m-0" aria-hidden="true">{r.feel}</p>
        <div className="grade">
          {[1, 2, 3, 4, 5].map((n) => (
            <button key={n} type="button" className="chip" aria-pressed={felt === n} aria-label={`${n}: ${r.feelings[n - 1]}`} disabled={feeling.isPending} onClick={() => feeling.mutate(felt === n ? null : n)}>{n}</button>
          ))}
        </div>
        <p className="grade-ends" aria-hidden="true"><span>{r.feelings[0]}</span><span>{r.feelings[4]}</span></p>
      </div>
      {feeling.isError && <p className="error" role="alert">{errorText(feeling.error)}</p>}
      {data.suggestion && <Suggestion suggestion={data.suggestion} />}
      <p className="subtle small">{r.basis}</p>
    </section>
  );
}

function Suggestion({ suggestion }: { suggestion: NonNullable<Recovery['suggestion']> }) {
  const t = useT();
  const r = t.recovery;
  const { action, session, minutes, notes } = suggestion;
  const name = `${sessionName(session, t)}, ${hours(session.minutes * 60)} h`;
  return (
    <div className="suggestion" role="status">
      <p><strong>{action === 'easier' ? r.easier(hours((minutes ?? 0) * 60)) : r.actions[action]}</strong></p>
      <p className="subtle">{r.planned(name)}</p>
      {notes.map((note) => r.notes[note]).filter(Boolean).map((note) => <p key={note} className="subtle small">{note}</p>)}
      <p><Link to={`/plan/sessions/${session.id}`} className="button" viewTransition>{r.toSession}</Link></p>
    </div>
  );
}

/** The last day of the week that has the value. */
function latest(days: DayValues[], has: (day: DayValues) => number | null): DayValues | undefined {
  return [...days].reverse().find((day) => has(day) !== null);
}

function NoData({ text }: { text: string }) {
  return (
    <div>
      <p><span className="badge">{useT().recovery.noData}</span></p>
      <p className="sub">{text}</p>
    </div>
  );
}

function Value({ value, unit, children }: { value: string; unit: string; children: ReactNode }) {
  return (
    <div>
      <p className="fig"><b>{value}</b> <small>{unit}</small></p>
      <p className="sub">{children}</p>
    </div>
  );
}

function Sleep({ days }: { days: DayValues[] }) {
  const t = useT();
  const f = useFormat();
  const r = t.recovery;
  const last = latest(days, (day) => day.sleep_seconds);
  return (
    <Tile order={0} className="broad" title={r.sleep} icon={<MoonIcon />}>
      {last ? (
        <>
          <Value value={hours(last.sleep_seconds!)} unit={t.today.hoursUnit}>
            {[last === days.at(-1) ? r.lastNight : r.nightTo(f.short(last.day)), last.sleep_score !== null && r.score(last.sleep_score)].filter(Boolean).join(' · ')}
          </Value>
          <Columns
            label={r.sleep}
            plot="3.5rem"
            columns={days.map((day) => ({
              key: day.day,
              axis: f.weekday(day.day),
              now: day === last,
              words: `${f.long(day.day)}: ${day.sleep_seconds === null ? r.noData : `${hours(day.sleep_seconds)} h`}`,
              parts: [{ value: day.sleep_seconds ?? 0, quiet: day !== last }],
            }))}
          />
        </>
      ) : <NoData text={r.sleepNone} />}
    </Tile>
  );
}

function Hrv({ data }: { data: Recovery }) {
  const t = useT();
  const f = useFormat();
  const r = t.recovery;
  const { week_mean: mean, low, high, nights, needed, learning } = data.hrv;
  const last = latest(data.days, (day) => day.hrv);
  const spark = <Spark values={data.days.map((day) => day.hrv)} words={data.days.map((day) => `${f.long(day.day)}: ${day.hrv === null ? r.noData : `${day.hrv} ms`}`)} />;
  return (
    <Tile order={1} className="broad" title={r.hrv} icon={<PulseIcon />}>
      {!last && !nights ? <NoData text={r.hrvNone} /> : low === null || high === null || mean === null ? (
        <>
          <div>
            <p className="txt">{learning ? r.learning : r.tooFew}</p>
            <p className="sub">{[r.nights(nights, needed), last && r.lastValue(`${last.hrv} ms`)].filter(Boolean).join(' ')}</p>
          </div>
          {spark}
        </>
      ) : (
        <>
          <Value value={f.number(Math.round(mean))} unit={r.msWeek}>
            {r.usual(Math.round(low), Math.round(high))}{mean < low && ` ${r.below}`}
          </Value>
          {spark}
        </>
      )}
    </Tile>
  );
}

function Resting({ days }: { days: DayValues[] }) {
  const t = useT();
  const f = useFormat();
  const r = t.recovery;
  const last = latest(days, (day) => day.resting_heart_rate);
  return (
    <Tile order={2} className="broad" title={r.resting} icon={<HeartIcon />}>
      {last ? (
        <>
          <Value value={String(last.resting_heart_rate)} unit={r.beats}>{last === days.at(-1) ? r.today : f.short(last.day)}</Value>
          <Spark values={days.map((day) => day.resting_heart_rate)} words={days.map((day) => `${f.long(day.day)}: ${day.resting_heart_rate ?? r.noData}`)} />
        </>
      ) : <NoData text={r.restingNone} />}
    </Tile>
  );
}

function Battery({ days }: { days: DayValues[] }) {
  const t = useT();
  const f = useFormat();
  const r = t.recovery;
  const last = latest(days, (day) => day.battery_last);
  return (
    <Tile order={3} className="broad" title="Body Battery" icon={<BoltIcon />}>
      {last ? (
        <>
          <Value value={String(last.battery_last)} unit={r.ofHundred}>
            {[last === days.at(-1) ? r.lastSync : f.short(last.day), last.battery_low !== null && last.battery_high !== null && r.between(last.battery_low, last.battery_high)].filter(Boolean).join(' · ')}
          </Value>
          <div className="level" aria-hidden="true"><i style={{ '--value': `${last.battery_last}%` } as CSSProperties} /></div>
        </>
      ) : <NoData text={r.batteryNone} />}
    </Tile>
  );
}
