import type { CSSProperties, ReactNode } from 'react';
import type { Balance, Challenge, Topic } from '../../lib/types';
import { progressText } from '../../lib/balance';
import { useFormat } from '../../hooks/useFormat';
import { useT } from '../../i18n';
import { CheckIcon, HeartIcon, RepeatIcon, ShoeIcon, SkipIcon } from '../../components/Icons';
import { SettingGroup, SettingRow } from '../../components/SettingRow';
import type { PartProps } from './Balance';

const ICON: Record<Topic, () => ReactNode> = { everyday: ShoeIcon, recovery: HeartIcon, habit: RepeatIcon };

/** One small thing for today, or none. No points, no streaks: tomorrow starts afresh. */
export function ChallengeOfTheDay({ challenge, evening, act, busy }: PartProps & { challenge: Balance['challenge']; evening: boolean }) {
  const t = useT();
  const c = t.balance.challenge;
  const { offers, chosen, declined, yesterday } = challenge;
  const choose = (key: string | null) => act({ path: 'challenge', method: 'PUT', body: { key } });
  // In the evening there is nothing left to choose from
  const again = !evening && (chosen || declined) && (
    <button type="button" className="button small quiet" disabled={busy} onClick={() => act({ path: 'challenge', method: 'DELETE' })}>{c.again}</button>
  );
  const without = declined && !evening;
  if (!offers.length && !chosen && !without && !yesterday) return null;
  return (
    <SettingGroup title={c.title} action={again}>
      {yesterday && <Result challenge={yesterday} />}
      {offers.map((offer) => {
        const Icon = ICON[offer.topic];
        return <SettingRow key={offer.key} icon={<Icon />} title={offer.text} value={c.topics[offer.topic]} onAct={() => choose(offer.key)} disabled={busy} />;
      })}
      {offers.length > 0 && <SettingRow icon={<SkipIcon />} title={c.none} value={c.noneHint} onAct={() => choose(null)} disabled={busy} />}
      {chosen && <Chosen challenge={chosen} act={act} busy={busy} />}
      {without && <li><div className="row"><span className="row-icon"><SkipIcon /></span><span className="main"><span className="title">{c.declined}</span><span className="meta">{c.noneHint}</span></span></div></li>}
    </SettingGroup>
  );
}

/** What was measured says itself whether it is done; everything else is ticked by hand. */
function Chosen({ challenge, act, busy }: PartProps & { challenge: Challenge }) {
  const t = useT();
  const f = useFormat();
  const c = t.balance.challenge;
  const { measure, value, target, text, topic, done } = challenge;
  if (measure === null) {
    return (
      <li>
        <button type="button" className="row" role="switch" aria-checked={done === true} disabled={busy} onClick={() => act({ path: 'challenge/done', method: 'PUT', body: { done: !done } })}>
          <span className={done ? 'tick on' : 'tick'} aria-hidden="true"><CheckIcon /></span>
          <span className="main"><span className="title">{text}</span><span className="meta">{done ? c.done : c.topics[topic]}</span></span>
        </button>
      </li>
    );
  }
  const Icon = ICON[topic];
  return (
    <li>
      <div className="row">
        <span className="row-icon"><Icon /></span>
        <span className="main">
          <span className="title">{text}</span>
          <span className="meta">{measure === 'sleep' ? c.tomorrow : (progressText(challenge, t, f) ?? c.noValue)}</span>
          {measure !== 'sleep' && value !== null && target ? <span className="level" aria-hidden="true"><i style={{ '--value': `${Math.min(100, (100 * value) / target)}%` } as CSSProperties} /></span> : null}
        </span>
        {done && <span className="badge ok"><CheckIcon />{c.done}</span>}
      </div>
    </li>
  );
}

/** Yesterday's challenge was about the night: only now is it known. */
function Result({ challenge }: { challenge: Challenge }) {
  const t = useT();
  const f = useFormat();
  const c = t.balance.challenge;
  return (
    <li>
      <div className="row">
        <span className="row-icon"><HeartIcon /></span>
        <span className="main"><span className="title">{c.yesterday(challenge.text)}</span><span className="meta">{progressText(challenge, t, f) ?? c.noValue}</span></span>
        {challenge.done !== null && <span className={challenge.done ? 'badge ok' : 'badge'}>{challenge.done ? <><CheckIcon />{c.done}</> : c.notDone}</span>}
      </div>
    </li>
  );
}
