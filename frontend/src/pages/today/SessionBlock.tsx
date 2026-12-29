import { Link } from 'react-router-dom';
import type { PlannedSession, SessionAdvice } from '../../lib/types';
import { adaptationText, noteTexts, RECOMMENDED, suggestionText } from '../../lib/balance';
import { sessionName } from '../../lib/plan';
import { hours } from '../../lib/training';
import { useFormat } from '../../hooks/useFormat';
import { useT } from '../../i18n';
import { CheckIcon } from '../../components/Icons';
import { SportMark } from '../../components/Sport';
import type { PartProps } from './Balance';

/** Which session it is and how long; the name leads to all of it. */
export function SessionHead({ session, withDay }: { session: PlannedSession; withDay?: boolean }) {
  const t = useT();
  const f = useFormat();
  const { state } = session;
  return (
    <div className="with-sport">
      <SportMark group={session.group} />
      <p className="what">
        <Link to={`/plan/sessions/${session.id}`} viewTransition>{sessionName(session, t)}</Link>
        <span className="subtle small">
          {[withDay && f.short(session.day), `${hours(session.activity?.seconds ?? session.minutes * 60)} h`, state !== 'planned' && state !== 'done' && state !== 'missed' && t.plan.states[state]].filter(Boolean).join(' · ')}
        </span>
      </p>
      {state === 'done' && <span className="badge ok"><CheckIcon />{t.plan.today.done}</span>}
    </div>
  );
}

interface SessionBlockProps extends PartProps {
  advice: SessionAdvice;
  /** The first thing to decide on the page: only there the suggested button is filled */
  first?: boolean;
  withDay?: boolean;
}

/** A session with what is suggested for it. Nothing changes until a button is tapped, and every change can be taken back. */
export function SessionBlock({ advice, first, withDay, act, busy }: SessionBlockProps) {
  const t = useT();
  const f = useFormat();
  const b = t.balance;
  const { session, action, options, notes, move_to: to } = advice;
  const { adaptation, state } = session;
  const open = state === 'planned';
  const path = `sessions/${session.id}`;
  const changed = adaptationText(session, t, f);
  const text = open && !adaptation ? suggestionText(advice, t) : null;
  return (
    <div className="suggestion">
      <SessionHead session={session} withDay={withDay} />
      {text && <p><strong>{text}</strong></p>}
      {open && !adaptation && noteTexts(notes, t).map((note) => <p key={note} className="subtle small">{note}</p>)}
      {changed && <p className="subtle small">{changed}</p>}
      {options.length > 0 && (
        <div className="button-row mt-0">
          {options.map((option) => (
            <button
              key={option}
              type="button"
              className={first && action !== 'keep' && option === RECOMMENDED[action] ? 'button primary' : 'button'}
              disabled={busy}
              onClick={() => act({ path, method: 'POST', body: { action: option } }, option === 'keep' ? undefined : b.adapted.done)}
            >
              {option === 'move' ? b.options.move(to ? f.short(to) : '') : b.options[option]}
            </button>
          ))}
        </div>
      )}
      {adaptation?.can_undo && (
        <div className="button-row mt-0">
          <button type="button" className="button quiet" disabled={busy} onClick={() => act({ path, method: 'DELETE' }, b.adapted.undone)}>{b.adapted.undo}</button>
        </div>
      )}
    </div>
  );
}

/** What a vacation concerns this week, taken over with one tap; from two sessions on that is less work. */
export function AllAway({ count, act, busy }: PartProps & { count: number }) {
  const b = useT().balance;
  if (count < 2) return null;
  return (
    <div className="suggestion">
      <p><strong>{b.away.text(count)}</strong></p>
      <p className="subtle small">{b.away.hint}</p>
      <div className="button-row mt-0">
        <button type="button" className="button primary" disabled={busy} onClick={() => act({ path: 'vacation', method: 'POST' }, b.adapted.done)}>{b.away.accept}</button>
      </div>
    </div>
  );
}
