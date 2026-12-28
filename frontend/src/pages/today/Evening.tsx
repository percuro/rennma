import type { Amount, Evening, Morning, Plan } from '../../lib/types';
import { toDecide } from '../../lib/balance';
import { sessionName } from '../../lib/plan';
import { hours } from '../../lib/training';
import { useFormat } from '../../hooks/useFormat';
import { useT } from '../../i18n';
import { ActivityLine, SportMark } from '../../components/Sport';
import type { PartProps } from './Balance';
import { MorningPart, NextSession, Why } from './Morning';
import { Readings, type Reading } from './Night';
import { AllAway, SessionBlock } from './SessionBlock';

interface EveningProps extends PartProps {
  evening: Evening;
  morning: Morning;
  plan: Plan | null;
}

/** What the day was, against the plan and against what is usual; then what comes tomorrow. */
export function EveningPart({ evening, morning, plan, act, busy }: EveningProps) {
  const t = useT();
  const f = useFormat();
  const b = t.balance;
  const { minutes_done: done, minutes_planned: planned } = evening;
  const usual = ({ value, usual }: Amount) => (value === null || usual === null ? null : b.usual(f.number(Math.round(usual))));
  const amount = ({ value }: Amount) => (value === null ? null : f.number(Math.round(value)));
  const readings: Reading[] = [
    { label: b.values.steps, value: amount(evening.steps), sub: usual(evening.steps) },
    { label: b.values.floors, value: amount(evening.floors), sub: usual(evening.floors) },
    { label: b.values.stress, value: amount(evening.stress), sub: usual(evening.stress) },
    {
      label: b.values.battery,
      value: evening.battery_last === null ? null : f.number(evening.battery_last),
      sub: evening.battery_charged === null || evening.battery_drained === null ? null : b.batteryDay(evening.battery_charged, evening.battery_drained),
    },
  ];
  // Still to be done or decided today, and what an injury or a vacation concerns later this week
  const open = morning.sessions.filter((one) => one.session.state !== 'done');
  const { away, first } = toDecide([...open, ...morning.later]);
  return (
    <>
      {done > 0 ? (
        <p className="fig"><b>{hours(done * 60)}</b> <small>{planned ? b.trainedOf(hours(planned * 60)) : b.trained}</small></p>
      ) : (
        <div>
          <p className="txt">{planned === 0 ? t.plan.today.rest : b.noTraining}</p>
          {!!planned && <p className="subtle">{b.noTrainingPlanned(hours(planned * 60))}</p>}
        </div>
      )}
      {evening.activities.length > 0 && <ul className="list">{evening.activities.map((activity) => <ActivityLine key={activity.id} activity={activity} />)}</ul>}
      <AllAway count={away} act={act} busy={busy} />
      {open.map((one) => <SessionBlock key={one.session.id} advice={one} first={one === first} act={act} busy={busy} />)}
      {readings.some((one) => one.value !== null) && <Readings label={b.day} readings={readings} />}
      {evening.late && <p className="subtle small">{b.late}</p>}
      <Tomorrow evening={evening} plan={plan} />
      {morning.later.length > 0 && (
        <div className="later">
          <h3>{b.later}</h3>
          <p className="subtle small">{b.laterHint}</p>
          {morning.later.map((one) => <SessionBlock key={one.session.id} advice={one} withDay first={one === first} act={act} busy={busy} />)}
        </div>
      )}
      <details className="known">
        <summary>{b.thisMorning}</summary>
        {/* The sessions stand above already, and so does the way to change them */}
        <div className="pane"><MorningPart morning={{ ...morning, sessions: [], later: [], why: [], has_plan: false }} plan={null} act={act} busy={busy} /></div>
      </details>
      <Why morning={morning} more={evening.why} />
    </>
  );
}

/** Tomorrow's session and when to go to bed for it. Whether it stays, the morning decides. */
function Tomorrow({ evening, plan }: { evening: Evening; plan: Plan | null }) {
  const t = useT();
  const b = t.balance;
  const { tomorrow, bedtime } = evening;
  if (!evening.tomorrow_planned && !bedtime) return null;
  return (
    <div className="tomorrow">
      <h3>{b.tomorrow}</h3>
      {tomorrow.map((session) => (
        <div key={session.id} className="with-sport">
          <SportMark group={session.group} />
          <p className="what">{sessionName(session, t)}<span className="subtle small">{hours(session.minutes * 60)} h</span></p>
        </div>
      ))}
      {tomorrow.length > 0 && <p className="subtle small">{b.tomorrowOpen}</p>}
      {evening.tomorrow_planned && tomorrow.length === 0 && <><p>{b.tomorrowRest}</p><NextSession plan={plan} /></>}
      {bedtime && <p>{b.bedtime(bedtime.at, bedtime.wake, hours(bedtime.sleep_minutes * 60))}</p>}
    </div>
  );
}
