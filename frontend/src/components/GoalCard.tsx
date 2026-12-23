import { useNavigate, Link } from 'react-router-dom';
import type { Block, Goal, Plan, Season, Suggestion } from '../lib/types';
import { errorText } from '../lib/api';
import { mondayOf } from '../lib/dates';
import { focusReason } from '../lib/plan';
import { useFormat } from '../hooks/useFormat';
import { useChangeSetup } from '../hooks/usePlan';
import { useSeasonWords } from '../hooks/useSeasonWords';
import { useT } from '../i18n';
import { useFeedback } from './feedback-context';

interface GoalCardProps {
  plan: Plan;
  /** Something else on the page comes first */
  second?: boolean;
}

/** What the plan is for: the one dark card. Without a plan, the way to one. */
export function GoalCard({ plan, second }: GoalCardProps) {
  const t = useT();
  const { goal, block, season, suggestion } = plan;
  if (goal && season) return <GoalAhead goal={goal} season={season} plan={plan} />;
  if (block && season) return <BlockRunning block={block} season={season} plan={plan} />;
  if (suggestion) return <SuggestionCard suggestion={suggestion} today={plan.today} second={second} />;
  return (
    <section className="card feature goal-none">
      <h2>{goal ? goal.name : t.plan.none.title}</h2>
      <p>{goal ? t.plan.none.profileText : t.plan.none.text}</p>
      <div className="button-row"><Link className={second ? 'button' : 'button primary'} to="/plan/setup" viewTransition>{t.plan.none.action}</Link></div>
    </section>
  );
}

/** The goal of the season with the days until then. */
function GoalAhead({ goal, season, plan }: { goal: Goal; season: Season; plan: Plan }) {
  const f = useFormat();
  const g = useT().plan.goal;
  const words = useSeasonWords(plan);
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
      {words && <div className="phase"><span>{words}</span><Weeks season={season} /></div>}
      <Link className="cover" to="/plan" aria-label={`${goal.name}: ${g.open}`} viewTransition />
    </section>
  );
}

/** The next race on the way is worth a word this many days before */
const SOON = 21;

/** Weeks without a race: the focus, and how far they are. */
function BlockRunning({ block, season, plan }: { block: Block; season: Season; plan: Plan }) {
  const t = useT();
  const f = useFormat();
  const b = t.plan.block;
  const { current, weeks } = season;
  const name = t.plan.focuses[block.focus].name;
  const race = plan.races.find((entry) => entry.days_left <= SOON);
  const words = [current && weeks[current - 1]?.recovery && t.plan.recoveryWeek, race && b.nextRace(race.name, race.days_left)].filter(Boolean).join(' · ');
  return (
    <section className="card feature goal" aria-label={b.kicker}>
      <div>
        <p className="kicker">{b.kicker}</p>
        <h2>{name}</h2>
        <p className="when">{t.plan.setup.sports[block.sport] ?? block.sport} · {block.renews ? b.renews : b.until(f.dayMonth(block.end))}</p>
      </div>
      {current
        ? <p className="countdown"><span className="sr-only">{b.weekSr} </span><b>{current}</b> <span>{b.ofWeeks(weeks.length)}</span></p>
        : <p className="when">{b.from(f.dayMonth(block.start))}</p>}
      <div className="phase">
        {words && <span>{words}</span>}
        <Weeks season={season} />
      </div>
      <Link className="cover" to="/plan" aria-label={`${name}: ${t.plan.goal.open}`} viewTransition />
    </section>
  );
}

const Weeks = ({ season }: { season: Season }) => (
  <div className="segments" aria-hidden="true">
    {season.weeks.map((week, index) => <i key={week.start} className={index < (season.current ?? 0) ? 'on' : undefined} />)}
  </div>
);

/** What the last weeks speak for, to take over or to choose otherwise. `next`: after the weeks that end now */
export function SuggestionCard({ suggestion, today, second, next }: { suggestion: Suggestion; today: string; second?: boolean; next?: boolean }) {
  const t = useT();
  const f = useFormat();
  const b = t.plan.block;
  const { toast } = useFeedback();
  const navigate = useNavigate();
  const change = useChangeSetup();
  const { sport, focus, weeks, start } = suggestion;
  const later = start > mondayOf(today);
  const take = () =>
    change.mutate([{ what: 'block', data: { sport, focus, weeks, start: later ? 'next_week' : 'this_week' } }], {
      onSuccess: () => {
        toast(b.taken);
        navigate('/plan', { viewTransition: true });
      },
    });
  return (
    <section className="card feature goal-none" aria-label={b.suggested}>
      <div>
        <p className="kicker">{next ? `${b.then}: ${b.suggested}` : b.suggested}</p>
        <h2>{t.plan.focuses[focus].name}, {b.weeks(weeks)}</h2>
        <p className="when">{[t.plan.setup.sports[sport] ?? sport, later && b.from(f.dayMonth(start))].filter(Boolean).join(' · ')}</p>
      </div>
      <p>{focusReason(suggestion, t)}</p>
      <div className="button-row">
        <button type="button" className={second ? 'button' : 'button primary'} disabled={change.isPending} onClick={take}>{b.take}</button>
        <Link className="button quiet" to="/plan/setup/goal" viewTransition>{b.other}</Link>
      </div>
      {change.isError && <p className="error" role="alert">{errorText(change.error)}</p>}
    </section>
  );
}
