import type { CSSProperties, ReactNode } from 'react';
import type { Balance, Challenge, Topic } from '../../lib/types';
import { errorText } from '../../lib/api';
import { progressText, type Track } from '../../lib/balance';
import { useTrackChallenge } from '../../hooks/useBalance';
import { useFormat } from '../../hooks/useFormat';
import { useGarmin, useSyncNow } from '../../hooks/useGarmin';
import { useSession } from '../../hooks/useSession';
import { useT } from '../../i18n';
import { CheckIcon, HeartIcon, MinusIcon, PlusIcon, RepeatIcon, ShoeIcon, SkipIcon, SyncIcon } from '../../components/Icons';
import { SettingGroup, SettingRow } from '../../components/SettingRow';
import type { PartProps } from './Balance';

const ICON: Record<Topic, () => ReactNode> = { everyday: ShoeIcon, recovery: HeartIcon, habit: RepeatIcon };

/**
 * One small thing for today, or none. No points, no streaks: tomorrow starts afresh.
 * What was chosen is followed through the day: counted or ticked with one tap, or read from the watch.
 */
export function ChallengeOfTheDay({ challenge, evening, act, busy }: PartProps & { challenge: Balance['challenge']; evening: boolean }) {
  const t = useT();
  const c = t.balance.challenge;
  const track = useTrackChallenge();
  const { offers, chosen, declined, yesterday } = challenge;
  const choose = (key: string | null) => act({ path: 'challenge', method: 'PUT', body: { key } }, key ? c.onTop : undefined);
  // In the evening there is nothing left to choose from
  const again = !evening && (chosen || declined) && (
    <button type="button" className="button small quiet" disabled={busy} onClick={() => act({ path: 'challenge', method: 'DELETE' })}>{c.again}</button>
  );
  const without = declined && !evening;
  if (!offers.length && !chosen && !without && !yesterday) return null;
  const follow = { onTrack: track.mutate, busy };
  return (
    <>
      <SettingGroup title={c.title} action={again}>
        {chosen && (chosen.measure !== null ? <Measured challenge={chosen} /> : chosen.target !== null ? <Counted challenge={chosen} {...follow} /> : <Ticked challenge={chosen} {...follow} />)}
        {yesterday && <Result challenge={yesterday} />}
        {offers.map((offer) => {
          const Icon = ICON[offer.topic];
          const times = offer.measure === null && offer.target !== null && t.challenges.timesADay(offer.target);
          return <SettingRow key={offer.key} icon={<Icon />} title={offer.text} value={[c.topics[offer.topic], times].filter(Boolean).join(' · ')} onAct={() => choose(offer.key)} disabled={busy} />;
        })}
        {offers.length > 0 && <SettingRow icon={<SkipIcon />} title={c.none} value={c.noneHint} onAct={() => choose(null)} disabled={busy} />}
        {without && <li><div className="row"><span className="row-icon"><SkipIcon /></span><span className="main"><span className="title">{c.declined}</span><span className="meta">{c.noneHint}</span></span></div></li>}
      </SettingGroup>
      {track.isError && <p className="error" role="alert">{errorText(track.error)}</p>}
    </>
  );
}

interface FollowProps {
  challenge: Challenge;
  onTrack: (change: Track) => void;
  busy: boolean;
}

/** Done once: a tap on the row ticks it, another one takes that back. */
function Ticked({ challenge: { text, topic, done }, onTrack, busy }: FollowProps) {
  const c = useT().balance.challenge;
  return (
    <li>
      <button type="button" className="row" role="switch" aria-checked={done === true} disabled={busy} onClick={() => onTrack({ done: !done })}>
        <span className={done ? 'tick on' : 'tick'} aria-hidden="true"><CheckIcon /></span>
        <span className="main"><span className="title">{text}</span><span className="meta">{done ? c.done : c.topics[topic]}</span></span>
      </button>
    </li>
  );
}

/** Done several times a day: one tap for each. */
function Counted({ challenge: { text, topic, value, target, done }, onTrack, busy }: FollowProps) {
  const f = useFormat();
  const c = useT().balance.challenge;
  const count = value ?? 0;
  const most = target ?? 1;
  const Icon = ICON[topic];
  return (
    <li>
      <div className="row" role="group" aria-label={text}>
        {done ? <span className="tick on" aria-hidden="true"><CheckIcon /></span> : <span className="row-icon"><Icon /></span>}
        <span className="main">
          <span className="title">{text}</span>
          <span className="meta" role="status">{[c.counted(f.number(count), f.number(most)), done && c.done].filter(Boolean).join(' · ')}</span>
          <Progress value={count} target={most} />
        </span>
        <span className="counter">
          <button type="button" className="icon-button" aria-label={c.less} disabled={busy || count === 0} onClick={() => onTrack({ count: count - 1 })}><MinusIcon /></button>
          <button type="button" className="icon-button more" aria-label={c.more} disabled={busy || count >= most} onClick={() => onTrack({ count: count + 1 })}><PlusIcon /></button>
        </span>
      </div>
    </li>
  );
}

/** What the watch counts: how much is still missing, as of when, and the way to ask again. */
function Measured({ challenge }: { challenge: Challenge }) {
  const t = useT();
  const f = useFormat();
  const c = t.balance.challenge;
  const { today } = useSession();
  const garmin = useGarmin().data;
  const sync = useSyncNow();
  const { measure, value, target, text, topic, done } = challenge;
  const Icon = ICON[topic];
  const byDay = measure !== 'sleep';
  const working = garmin?.busy === true || sync.isPending;
  const missing = byDay && !done && value !== null && target !== null && value < target ? c.missing(f.number(target - value)) : null;
  const asOf = byDay && !done && garmin?.last_sync_at ? c.asOf(f.recent(garmin.last_sync_at, today)) : null;
  return (
    <li>
      <div className="row">
        <span className="row-icon"><Icon /></span>
        <span className="main">
          <span className="title">{text}</span>
          <span className="meta">{byDay ? (progressText(challenge, t, f) ?? c.noValue) : c.tomorrow}</span>
          {byDay && value !== null && target ? <Progress value={value} target={target} /> : null}
          {(missing || asOf) && <span className="meta">{[missing, asOf].filter(Boolean).join(' · ')}</span>}
        </span>
        {done && <span className="badge ok"><CheckIcon />{c.done}</span>}
        {byDay && !done && garmin?.state === 'ok' && (
          <button type="button" className="icon-button" aria-label={t.garmin.syncNow} disabled={working} onClick={() => sync.mutate()}><SyncIcon /></button>
        )}
      </div>
    </li>
  );
}

const Progress = ({ value, target }: { value: number; target: number }) => (
  <span className="level" aria-hidden="true"><i style={{ '--value': `${Math.min(100, (100 * value) / target)}%` } as CSSProperties} /></span>
);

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
