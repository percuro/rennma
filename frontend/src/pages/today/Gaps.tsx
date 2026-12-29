import { useId } from 'react';
import { Link } from 'react-router-dom';
import type { Pause, Plan } from '../../lib/types';
import { errorText } from '../../lib/api';
import { hours } from '../../lib/training';
import { useAnswerPause, useChangeSession } from '../../hooks/usePlan';
import { useFormat } from '../../hooks/useFormat';
import { useT } from '../../i18n';
import { useFeedback } from '../../components/feedback-context';
import { SessionHead } from './SessionBlock';

/**
 * After some time without training: how it goes on. Asked once, without a word about what was missed;
 * the plan has already made the week smaller by itself.
 */
export function PauseCard({ plan, pause }: { plan: Plan; pause: Pause }) {
  const t = useT();
  const id = useId();
  const p = t.plan.pause;
  const { toast } = useFeedback();
  const answer = useAnswerPause();
  const say = (restart: boolean) =>
    answer.mutate({ last: pause.last, restart }, { onSuccess: () => toast(restart ? p.restarted : p.kept) });
  const time = `${hours(pause.hours * 3600)}\u00a0h`;
  return (
    <section className="card pane" aria-labelledby={id}>
      <h2 id={id} className="m-0">{pause.over ? p.back : p.title}</h2>
      <p className="m-0">{p.free(pause.days, pause.over)} {pause.lighter ? p.lighter : p.same}</p>
      <div className="button-row mt-0">
        <button type="button" className="button" disabled={answer.isPending} onClick={() => say(false)}>{p.keep}</button>
        <button type="button" className="button" disabled={answer.isPending} onClick={() => say(true)}>{p.restart}</button>
        <Link className="button quiet" to="/plan/setup/goal" viewTransition>{plan.goal ? p.moveRace : p.other}</Link>
      </div>
      <p className="subtle small m-0">{plan.goal ? p.restartGoal(time) : p.restartBlock(time)}</p>
      {answer.isError && <p className="error m-0" role="alert">{errorText(answer.error)}</p>}
    </section>
  );
}

/** Yesterday's session stayed undone: nothing has to be made up for, but it can be put on a day that is left. */
export function MissedSession({ missed: { session, move_to: to } }: { missed: NonNullable<Plan['missed']> }) {
  const t = useT();
  const f = useFormat();
  const m = t.plan.missed;
  const s = t.plan.session;
  const { toast } = useFeedback();
  const change = useChangeSession(session.id);
  const set = (what: { day: string } | { state: 'skipped' | 'done' }, said: string) => change.mutate(what, { onSuccess: () => toast(said) });
  const off = change.isPending;
  return (
    <div className="later">
      <h3>{m.title}</h3>
      <SessionHead session={session} />
      <p className="subtle small">{m.text}</p>
      <div className="button-row mt-0">
        {to && <button type="button" className="button small" disabled={off} onClick={() => set({ day: to }, s.movedTo(f.long(to)))}>{m.moveTo(f.short(to))}</button>}
        <button type="button" className="button small" disabled={off} onClick={() => set({ state: 'skipped' }, s.skipped)}>{s.skip}</button>
        <button type="button" className="button small" disabled={off} onClick={() => set({ state: 'done' }, s.ticked)}>{s.tick}</button>
      </div>
      {change.isError && <p className="error" role="alert">{errorText(change.error)}</p>}
    </div>
  );
}
