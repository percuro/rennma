import type { Ask, HealthEntry, HealthNow } from '../../lib/types';
import { afterwards, endedOn, entryStatus, limitsText } from '../../lib/balance';
import { errorText } from '../../lib/api';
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

/** What holds right now, and the way to say that one is ill or injured. Nobody else sees any of it. */
export function HealthNowPart({ health, today, asked, show }: HealthNowProps) {
  const t = useT();
  const f = useFormat();
  const h = t.health;
  const { toast } = useFeedback();
  const change = useChangeHealth();
  const over = (entry: HealthEntry) =>
    change.mutate({ what: 'save', id: entry.id, entry: endedOn(entry, today) }, { onSuccess: () => toast(h.wellSaved) });
  // While the question itself has the button, it is not there twice
  const asks = (entry: HealthEntry) => asked?.entry_id === entry.id && (asked.kind === 'still_ill' || asked.kind === 'injury_changed');
  return (
    <div className="health-now">
      {health.running.map((entry) => (
        <div key={entry.id} className="condition">
          <p><strong>{entryStatus(entry, t)}</strong></p>
          {entry.kind === 'injury' && <p className="subtle small">{limitsText(entry.sports.filter((sport) => sport.level !== 'free'), t)}</p>}
          {!asks(entry) && (
            <div className="button-row mt-0">
              <button type="button" className="button small" disabled={change.isPending} onClick={() => over(entry)}>{entry.kind === 'illness' ? h.well : h.fit}</button>
              <button type="button" className="button small quiet" onClick={() => show(`entry-${entry.id}`)}>{h.change}</button>
            </div>
          )}
        </div>
      ))}
      {afterwards(health, t, f).map((text) => <p key={text} className="subtle small">{text}</p>)}
      {health.see_doctor && <p className="small">{h.seeDoctor}</p>}
      {change.isError && <p className="error" role="alert">{errorText(change.error)}</p>}
      <div className="button-row mt-0">
        {!health.ill && <button type="button" className="button small quiet" onClick={() => show('ill')}>{h.ill}</button>}
        <button type="button" className="button small quiet" onClick={() => show('injured')}>{h.injured}</button>
        {health.cycle && <button type="button" className="button small quiet" onClick={() => show('period')}>{h.period}</button>}
      </div>
    </div>
  );
}
