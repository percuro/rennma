import { useId, type ReactNode } from 'react';
import type { Advice, Morning, Plan } from '../../lib/types';
import { adviceText, morningRules, noteTexts, sportName, toDecide } from '../../lib/balance';
import { sessionName } from '../../lib/plan';
import { useFormat } from '../../hooks/useFormat';
import { useT } from '../../i18n';
import { ClockIcon } from '../../components/Icons';
import type { PartProps } from './Balance';
import { Missed } from './lazyGaps';
import { Why } from './Morning';
import { AllAway, SessionBlock, SessionHead } from './SessionBlock';

interface TrainingProps extends PartProps {
  morning: Morning;
  plan: Plan | null;
  /** What keeps from training */
  children: ReactNode;
}

/**
 * What the page is opened for: today's training. Until the own impression is given only what is planned stands
 * here; what the night suggests for it would answer the question below.
 */
export function TrainingOfTheDay({ morning, plan, act, busy, children }: TrainingProps) {
  const t = useT();
  const id = useId();
  const b = t.balance;
  const { asks_feeling: asks, sessions, later, advice } = morning;
  const { away, first } = toDecide([...sessions, ...later]);
  const part = { act, busy };
  return (
    <section className="card pane balance" aria-labelledby={id}>
      <h2 id={id} className="tile-head"><ClockIcon />{b.training}</h2>
      {morning.has_plan && sessions.length === 0 && <div><p className="txt">{t.plan.today.rest}</p><NextSession plan={plan} /></div>}
      {asks ? (
        <>
          {sessions.map(({ session }) => <div key={session.id} className="suggestion"><SessionHead session={session} /></div>)}
          {sessions.some(({ session }) => session.state === 'planned') && <p className="subtle small">{b.afterFeeling}</p>}
        </>
      ) : (
        <>
          {advice && <TodaysAdvice advice={advice} />}
          <AllAway count={away} {...part} />
          {sessions.map((one) => <SessionBlock key={one.session.id} advice={one} first={one === first} {...part} />)}
          {later.length > 0 && (
            <div className="later">
              <h3>{b.later}</h3>
              <p className="subtle small">{b.laterHint}</p>
              {later.map((one) => <SessionBlock key={one.session.id} advice={one} withDay first={one === first} {...part} />)}
            </div>
          )}
        </>
      )}
      <Missed plan={plan} />
      {!asks && <Why rules={morningRules(morning)} />}
      {children}
    </section>
  );
}

/** On a day off: what comes next. */
export function NextSession({ plan }: { plan: Plan | null }) {
  const t = useT();
  const f = useFormat();
  const next = plan?.week?.sessions.find((session) => session.day > plan.today && session.state === 'planned');
  return next ? <p className="subtle">{t.balance.next(f.long(next.day).split(/[, ]/)[0], sessionName(next, t))}</p> : null;
}

/** Without a plan: how intense, how long, at which heart rate. */
function TodaysAdvice({ advice }: { advice: Advice }) {
  const t = useT();
  const a = t.balance.advice;
  const text = adviceText(advice, t);
  const feels = advice.heart_rate_from === null && advice.heart_rate_to === null && a.feels[advice.level];
  return (
    <>
      <p className="txt">{a.levels[advice.level]}</p>
      {text && advice.level !== 'rest' && <p><strong>{text}</strong></p>}
      {feels && <p className="subtle small">{feels}</p>}
      {noteTexts(advice.notes, t).map((note) => <p key={note} className="subtle small">{note}</p>)}
      {advice.sports.length > 0 && <p className="subtle small">{a.sports(advice.sports.map((sport) => sportName(sport, t)).join(', '))}</p>}
    </>
  );
}
