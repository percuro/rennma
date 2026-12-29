import type { Ask, HealthEntry, HealthNow } from '../../lib/types';
import { afterwards, endedOn, entryStatus, limitsText, vacationText } from '../../lib/balance';
import { errorText } from '../../lib/api';
import { daysBetween } from '../../lib/dates';
import { useChangeHealth } from '../../hooks/useHealth';
import { useFormat } from '../../hooks/useFormat';
import { useT } from '../../i18n';
import { useFeedback } from '../../components/feedback-context';

interface HealthNowProps {
  health: HealthNow;
  today: string;
  asked: Ask | null;
  show: (sheet: string) => void;
}

/** From when on a vacation that is still to come stands here: one of next summer is found in the profile */
const SOON_DAYS = 14;

/** What holds right now, and the way to say that one is ill, injured or on vacation. Nobody else sees any of it. */
export function HealthNowPart({ health, today, asked, show }: HealthNowProps) {
  const t = useT();
  const f = useFormat();
  const h = t.health;
  const { toast } = useFeedback();
  const change = useChangeHealth();
  const over = (entry: HealthEntry) =>
    change.mutate({ what: 'save', id: entry.id, entry: endedOn(entry, today) }, { onSuccess: () => toast(entry.kind === 'vacation' ? h.backSaved : h.wellSaved) });
  // While the question itself has the button, it is not there twice
  const asks = (entry: HealthEntry) => asked?.entry_id === entry.id && (asked.kind === 'still_ill' || asked.kind === 'injury_changed');
  // Well, fit or back again. A vacation of today alone ends by itself
  const canEnd = (entry: HealthEntry) => entry.kind !== 'vacation' || entry.start < today;
  const next = health.next_vacation;
  return (
    <div className="health-now">
      {health.running.map((entry) => (
        <div key={entry.id} className="condition">
          <p><strong>{entryStatus(entry, t, f)}</strong></p>
          {entry.kind === 'injury' && <p className="subtle small">{limitsText(entry.sports.filter((sport) => sport.level !== 'free'), t)}</p>}
          {entry.kind === 'vacation' && <p className="subtle small">{vacationText(entry, t)}</p>}
          {!asks(entry) && (
            <div className="button-row mt-0">
              {canEnd(entry) && <button type="button" className="button small" disabled={change.isPending} onClick={() => over(entry)}>{entry.kind === 'illness' ? h.well : entry.kind === 'vacation' ? h.back : h.fit}</button>}
              <button type="button" className="button small quiet" onClick={() => show(`entry-${entry.id}`)}>{h.change}</button>
            </div>
          )}
        </div>
      ))}
      {next && daysBetween(today, next.start) <= SOON_DAYS && (
        <div className="condition">
          <p><strong>{entryStatus(next, t, f)}</strong></p>
          <div className="button-row mt-0"><button type="button" className="button small quiet" onClick={() => show(`entry-${next.id}`)}>{h.change}</button></div>
        </div>
      )}
      {afterwards(health, t, f).map((text) => <p key={text} className="subtle small">{text}</p>)}
      {health.see_doctor && <p className="small">{h.seeDoctor}</p>}
      {change.isError && <p className="error" role="alert">{errorText(change.error)}</p>}
      <SayHealth ill={!!health.ill} away={health.running.some((entry) => entry.kind === 'vacation')} cycle={health.cycle} show={show} />
    </div>
  );
}

interface SayHealthProps {
  ill: boolean;
  away: boolean;
  cycle: boolean;
  show: (sheet: string) => void;
}

/** To say that one is ill, injured or on vacation: seldom needed, so one tap further away. */
export function SayHealth({ ill, away, cycle, show }: SayHealthProps) {
  const h = useT().health;
  return (
    <details className="known">
      <summary>{cycle ? h.sayWithPeriod : h.say}</summary>
      <div className="button-row mt-0">
        {!ill && <button type="button" className="button small" onClick={() => show('ill')}>{h.ill}</button>}
        <button type="button" className="button small" onClick={() => show('injured')}>{h.injured}</button>
        {!away && <button type="button" className="button small" onClick={() => show('vacation')}>{h.away}</button>}
        {cycle && <button type="button" className="button small" onClick={() => show('period')}>{h.period}</button>}
      </div>
    </details>
  );
}
