import { useState } from 'react';
import type { Advice, Morning, Plan } from '../../lib/types';
import { adviceText, noteTexts, sportName } from '../../lib/balance';
import { sessionName } from '../../lib/plan';
import { useFormat } from '../../hooks/useFormat';
import { useT } from '../../i18n';
import { Feeling } from '../../components/Feeling';
import { Rules } from '../../components/Rules';
import type { PartProps } from './Balance';
import { NightReadings } from './Night';
import { SessionBlock } from './SessionBlock';

interface MorningProps extends PartProps {
  morning: Morning;
  plan: Plan | null;
}

/** The own impression first; only then the night, and what both mean for today. */
export function MorningPart({ morning, plan, act, busy }: MorningProps) {
  const t = useT();
  const r = t.recovery;
  const { readiness, sessions, later, advice, night } = morning;
  if (morning.asks_feeling) return <AskFeeling morning={morning} act={act} busy={busy} />;
  const { level, based_on: basedOn } = readiness;
  const state = level ? r.levels[level] : r.unknown;
  const free = morning.has_plan && sessions.length === 0;
  const firstOpen = sessions.find((one) => one.options.length > 0 && one.action !== 'keep');
  return (
    <>
      <div>
        <p className="txt">{advice ? t.balance.advice.levels[advice.level] : free ? t.plan.today.rest : state}</p>
        {free && <NextSession plan={plan} />}
        {!advice && <p className="subtle small">{free && level && level !== 'good' ? `${state}. ` : ''}{basedOn.length > 0 ? r.basedOn(basedOn.map((what) => r.bases[what])) : r.unknownHint}</p>}
        <Felt morning={morning} act={act} busy={busy} />
      </div>
      {advice && <TodaysAdvice advice={advice} />}
      {sessions.map((one) => <SessionBlock key={one.session.id} advice={one} first={one === firstOpen} act={act} busy={busy} />)}
      {morning.waiting ? <p className="subtle small">{t.balance.waiting}</p> : night && <NightReadings night={night} />}
      {later.length > 0 && (
        <div className="later">
          <h3>{t.balance.later}</h3>
          <p className="subtle small">{t.balance.laterHint}</p>
          {later.map((one) => <SessionBlock key={one.session.id} advice={one} withDay first={!firstOpen && one === later.find((each) => each.options.length > 0 && each.action !== 'keep')} act={act} busy={busy} />)}
        </div>
      )}
      <Why morning={morning} />
    </>
  );
}

/** Before anything is said about the night: numbers seen first colour how one feels. */
function AskFeeling({ morning, act, busy }: PartProps & { morning: Morning }) {
  const b = useT().balance;
  return (
    <>
      <Feeling value={morning.feeling} disabled={busy} onPick={(feeling) => act({ path: 'feeling', method: 'PUT', body: { feeling } })} />
      <p className="subtle small">{b.impressionFirst}</p>
      <div className="button-row mt-0">
        <button type="button" className="button quiet" disabled={busy} onClick={() => act({ path: 'feeling', method: 'PUT', body: { feeling: null } })}>{b.skipFeeling}</button>
      </div>
    </>
  );
}

/** What was said, with a small way to say it differently. */
function Felt({ morning, act, busy }: PartProps & { morning: Morning }) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const { feeling } = morning;
  const pick = (value: number) => {
    act({ path: 'feeling', method: 'PUT', body: { feeling: value } });
    setOpen(false);
  };
  return open ? <div className="felt"><Feeling value={feeling} disabled={busy} onPick={pick} /></div> : (
    <p className="felt small">
      {feeling !== null && <span>{t.balance.felt(t.recovery.feelings[feeling - 1])} </span>}
      <button type="button" className="link-button" disabled={busy} onClick={() => setOpen(true)}>{feeling === null ? t.recovery.feel : t.balance.change}</button>
    </p>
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
    <div className="suggestion">
      {text && advice.level !== 'rest' && <p><strong>{text}</strong></p>}
      {feels && <p className="subtle small">{feels}</p>}
      {noteTexts(advice.notes, t).map((note) => <p key={note} className="subtle small">{note}</p>)}
      {advice.sports.length > 0 && <p className="subtle small">{a.sports(advice.sports.map((sport) => sportName(sport, t)).join(', '))}</p>}
    </div>
  );
}

/** The rules behind it, with the evidence and its limits; nothing twice. */
export function Why({ morning, more = [] }: { morning: Morning; more?: Morning['why'] }) {
  const t = useT();
  const all = [...morning.sessions.flatMap((one) => one.why), ...(morning.advice?.why ?? []), ...more, ...morning.why];
  const rules = all.filter((rule, index) => all.findIndex((other) => other.rule === rule.rule) === index);
  if (rules.length === 0) return null;
  return <details className="known"><summary>{t.balance.why}</summary><Rules rules={rules} /></details>;
}
