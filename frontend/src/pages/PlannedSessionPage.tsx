import { useState, type CSSProperties } from 'react';
import { Link, Navigate, useParams } from 'react-router-dom';
import type { SessionDetail } from '../lib/types';
import { apiUrl, errorText } from '../lib/api';
import { adaptationText } from '../lib/balance';
import { addDays, mondayOf } from '../lib/dates';
import { modalityName, sessionKind, sessionSport } from '../lib/plan';
import { duration, hours } from '../lib/training';
import { useFormat } from '../hooks/useFormat';
import { useChangeBalance } from '../hooks/useBalance';
import { useChangeSession, usePlannedSession } from '../hooks/usePlan';
import { useSession } from '../hooks/useSession';
import { useT } from '../i18n';
import { useFeedback } from '../components/feedback-context';
import { ChevronLeftIcon } from '../components/Icons';
import { queryState } from '../components/queryState';
import { Rules } from '../components/Rules';
import { ActivityLine, SportMark } from '../components/Sport';

/** The rule that no run is much longer than the longest one of the last weeks */
const LONGEST_RUN = 'run_single_session_spike';

export function PlannedSessionPage() {
  const id = Number(useParams().id);
  if (!Number.isSafeInteger(id) || id <= 0) return <Navigate to="/plan" replace />;
  return <Detail id={id} />;
}

function Detail({ id }: { id: number }) {
  const t = useT();
  const me = useSession();
  const session = usePlannedSession(id);
  const week = session.data?.week_start;
  const back = week && week !== mondayOf(me.today) ? `/plan?week=${week}` : '/plan';
  return (
    <>
      <Link className="back" to={back} viewTransition><ChevronLeftIcon />{t.plan.session.back}</Link>
      {queryState([session], !!session.data)}
      {session.data && <Session session={session.data} />}
    </>
  );
}

function Session({ session }: { session: SessionDetail }) {
  const t = useT();
  const f = useFormat();
  const s = t.plan.session;
  const race = session.kind === 'race';
  const untested = !session.devices.some((device) => device.tested);
  return (
    <>
      <div className="page-head with-mark">
        <SportMark group={session.group} />
        <div>
          <h1>{[sessionSport(session, t), !race && sessionKind(session, t)].filter(Boolean).join(', ')}</h1>
          <p className="subtle">
            {race && `${t.plan.kinds.race}, ${modalityName(session, t)} · `}{f.long(session.day)}{session.moved && ` (${s.moved})`} · {`${hours(session.minutes * 60)}\u00a0h`}
            {session.state !== 'planned' && <> · <span className="state">{t.plan.states[session.state]}</span></>}
          </p>
        </div>
      </div>
      <Adapted session={session} />
      <Actions session={session} />
      <NotToday session={session} />
      {session.activity && (
        <>
          <h2 className="label">{s.done}</h2>
          <ul className="group"><ActivityLine activity={session.activity} /></ul>
        </>
      )}
      <Steps session={session} />
      <Why session={session} />
      {session.devices.length > 0 && (
        <details className="card">
          <summary><h2 className="inline">{s.files}</h2>{untested && <> <span className="subtle small">{s.untested}</span></>}</summary>
          <p className="subtle">{s.filesHint}{untested && ` ${s.untestedHint}`}</p>
          <div className="button-row">
            {session.devices.map((device) => (
              <a key={device.key} className="button" href={apiUrl(`/v1/plan/sessions/${session.id}/workout?device=${device.key}`)} download>{s.file(device.label)}</a>
            ))}
          </div>
        </details>
      )}
    </>
  );
}

/** Changed after the balance of a day: what it was before, and the way back. */
function Adapted({ session }: { session: SessionDetail }) {
  const t = useT();
  const f = useFormat();
  const a = t.balance.adapted;
  const { toast } = useFeedback();
  const change = useChangeBalance();
  const text = adaptationText(session, t, f);
  // "Stays as planned" is an answer on "Today" and nothing to say here
  if (!text || session.adaptation!.action === 'kept') return null;
  return (
    <div className="adapted">
      <p className="subtle m-0">{text}</p>
      {session.adaptation!.can_undo && (
        <button type="button" className="button small" disabled={change.isPending} onClick={() => change.mutate({ path: `sessions/${session.id}`, method: 'DELETE' }, { onSuccess: () => toast(a.undone) })}>{a.undo}</button>
      )}
      {change.isError && <p className="error" role="alert">{errorText(change.error)}</p>}
    </div>
  );
}

/** What the person does with it. The day is chosen from the seven of its week. */
function Actions({ session }: { session: SessionDetail }) {
  const t = useT();
  const f = useFormat();
  const s = t.plan.session;
  const { toast } = useFeedback();
  const change = useChangeSession(session.id);
  const [moving, setMoving] = useState(false);
  const { state } = session;
  const set = (value: 'planned' | 'skipped' | 'done', message?: string) =>
    change.mutate({ state: value }, { onSuccess: () => message && toast(message) });
  const move = (day: string) =>
    change.mutate({ day }, { onSuccess: () => { setMoving(false); toast(s.movedTo(f.long(day))); } });
  // Done with an activity: there is nothing left to decide
  if (session.activity) return null;
  const open = state === 'planned' || state === 'missed';
  return (
    <div className="session-actions">
      {state === 'done' && <p className="subtle m-0">{s.doneByHand}</p>}
      <div className="button-row mt-0">
        {open && <button type="button" className="button primary" disabled={change.isPending} onClick={() => set('done', s.ticked)}>{s.tick}</button>}
        {/* A race has its day */}
        {open && session.kind !== 'race' && <button type="button" className="button" aria-expanded={moving} onClick={() => setMoving(!moving)}>{s.move}</button>}
        {open && <button type="button" className="button" disabled={change.isPending} onClick={() => set('skipped', s.skipped)}>{s.skip}</button>}
        {state === 'done' && <button type="button" className="button" disabled={change.isPending} onClick={() => set('planned')}>{s.untick}</button>}
        {state === 'skipped' && <button type="button" className="button primary" disabled={change.isPending} onClick={() => set('planned')}>{s.unskip}</button>}
      </div>
      {open && moving && (
        <div role="group" aria-label={s.moveTo} className="move">
          <p className="m-0 small">{s.moveTo}</p>
          <div className="chips">
            {Array.from({ length: 7 }, (_, index) => addDays(session.week_start, index)).map((day) => (
              <button key={day} type="button" className="chip" aria-pressed={day === session.day} disabled={change.isPending} onClick={() => (day === session.day ? setMoving(false) : move(day))}>
                {f.weekday(day)} {Number(day.slice(8))}<span className="sr-only">, {f.long(day)}</span>
              </button>
            ))}
          </div>
        </div>
      )}
      {change.isError && <p className="error" role="alert">{errorText(change.error)}</p>}
    </div>
  );
}

/** On the day itself: a way out that is not "skipped". What is entered there changes what "Today" suggests. */
function NotToday({ session }: { session: SessionDetail }) {
  const t = useT();
  const { today } = useSession();
  const s = t.plan.session;
  if (session.day !== today || session.activity || session.state !== 'planned') return null;
  return (
    <details className="known">
      <summary>{s.notToday}</summary>
      <p className="subtle">{s.notTodayText}</p>
      <div className="button-row mt-0">
        <Link className="button small" to="/">{s.feeling}</Link>
        <Link className="button small" to="/?open=ill">{t.health.ill}</Link>
        <Link className="button small" to="/?open=injured">{t.health.injured}</Link>
      </div>
    </details>
  );
}

/** How strong the colour of a stretch is: the harder, the stronger, like the heart rate zones */
const TONE = { low: 34, mid: 68, high: 100 };

function Steps({ session }: { session: SessionDetail }) {
  const t = useT();
  const s = t.plan.session;
  const drawn = session.blocks.flatMap((block) => Array.from({ length: block.repeat }, () => block.steps).flat());
  return (
    <section className="card pane">
      <h2 className="m-0">{s.steps}</h2>
      {session.blocks.length === 0 && <p className="subtle">{session.kind === 'race' ? s.race : s.free}</p>}
      {drawn.length > 1 && (
        <div className="zones" aria-hidden="true">
          {drawn.map((step, index) => <i key={index} style={{ '--v': step.seconds, '--tone': `${TONE[step.zone]}%` } as CSSProperties} />)}
        </div>
      )}
      {session.blocks.length > 0 && (
        <ol className="steps-list">
          {session.blocks.map((block, index) => (
            <li key={index} className={block.repeat > 1 ? 'repeated' : undefined}>
              {block.repeat > 1 && <p className="times">{s.repeat(block.repeat)}</p>}
              {block.steps.map((step, number) => (
                <div key={number} className="step">
                  <p><strong>{s.roles[step.role]}</strong> <span className="subtle">{s.zones[step.zone]}</span><span className="tail">{duration(step.seconds)}</span></p>
                  <p>{step.aims[0]}</p>
                  {step.aims.length > 1 && <p className="subtle small">{step.aims.slice(1).join(' · ')}</p>}
                </div>
              ))}
            </li>
          ))}
        </ol>
      )}
      {session.hints.map((hint) => <p key={hint}>{hint}</p>)}
      {session.kind === 'long' && session.why.some((rule) => rule.rule === LONGEST_RUN) && <p className="subtle small">{s.longest}</p>}
      {session.blocks.length > 0 && (
        <p className="subtle small">
          {{ own: s.ownAims, garmin: s.garminAims, both: s.bothAims, none: s.noAims }[session.aims_from ?? 'none']}
          {!session.aims_from && <> <Link to="/plan/setup">{s.enterAims}</Link></>}
        </p>
      )}
    </section>
  );
}

function Why({ session }: { session: SessionDetail }) {
  const s = useT().plan.session;
  if (session.why.length === 0) return null;
  return (
    <details className="card">
      <summary><h2 className="inline">{s.why}</h2></summary>
      <Rules rules={session.why} />
    </details>
  );
}
