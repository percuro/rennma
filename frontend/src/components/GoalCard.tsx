import { Link } from 'react-router-dom';
import type { Plan } from '../lib/types';
import { useFormat } from '../hooks/useFormat';
import { useSeasonWords } from '../hooks/useSeasonWords';
import { useT } from '../i18n';

/** The goal of the season with the days until then: the one dark card. Without a plan, the way to one
 * (`second`: something else on the page comes first). */
export function GoalCard({ plan, second }: { plan: Plan; second?: boolean }) {
  const t = useT();
  const f = useFormat();
  const g = t.plan.goal;
  const words = useSeasonWords(plan);
  const { goal, season } = plan;
  if (!goal || !season) {
    return (
      <section className="card feature goal-none">
        <h2>{goal ? goal.name : t.plan.none.title}</h2>
        <p>{goal ? t.plan.none.profileText : t.plan.none.text}</p>
        <div className="button-row"><Link className={second ? 'button' : 'button primary'} to="/plan/setup" viewTransition>{t.plan.none.action}</Link></div>
      </section>
    );
  }
  return (
    <section className="card feature goal" aria-label={g.kicker}>
      <div>
        <p className="kicker">{g.kicker}</p>
        <h2>{goal.name}</h2>
        <p className="when">{f.longYear(goal.day)}</p>
      </div>
      <p className="countdown">
        <b>{goal.days_left || g.today}</b> <span>{goal.days_left ? g.days(goal.days_left) : g.todayUnit}</span>
      </p>
      {words && (
        <div className="phase">
          <span>{words}</span>
          <div className="segments" aria-hidden="true">
            {season.weeks.map((week, index) => <i key={week.start} className={index < (season.current ?? 0) ? 'on' : undefined} />)}
          </div>
        </div>
      )}
      <Link className="cover" to="/plan" aria-label={`${goal.name}: ${g.open}`} viewTransition />
    </section>
  );
}
