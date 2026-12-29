import { useState } from 'react';
import type { Morning, Rule } from '../../lib/types';
import { useT } from '../../i18n';
import { Feeling } from '../../components/Feeling';
import { Rules } from '../../components/Rules';
import type { PartProps } from './Balance';
import { NightReadings } from './Night';

/** The own impression first; only then the night, and what both say about the day. */
export function MorningPart({ morning, act, busy }: PartProps & { morning: Morning }) {
  const t = useT();
  const r = t.recovery;
  const { readiness, sessions, advice, night } = morning;
  if (morning.asks_feeling) return <AskFeeling morning={morning} act={act} busy={busy} />;
  const { level, based_on: basedOn } = readiness;
  // "Ready for what is planned" says nothing on a day with nothing planned
  const free = morning.has_plan && sessions.length === 0 && level === 'good';
  return (
    <>
      <div>
        {!advice && !free && <p className="txt">{level ? r.levels[level] : r.unknown}</p>}
        {!advice && <p className="subtle small">{basedOn.length > 0 ? r.basedOn(basedOn.map((what) => r.bases[what])) : r.unknownHint}</p>}
        <Felt morning={morning} act={act} busy={busy} />
      </div>
      {morning.waiting ? <p className="subtle small">{t.balance.waiting}</p> : night && <NightReadings night={night} />}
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

/** The rules behind it, with the evidence and its limits; nothing twice. */
export function Why({ rules: all }: { rules: Rule[] }) {
  const t = useT();
  const rules = all.filter((rule, index) => all.findIndex((other) => other.rule === rule.rule) === index);
  if (rules.length === 0) return null;
  return <details className="known"><summary>{t.balance.why}</summary><Rules rules={rules} /></details>;
}
