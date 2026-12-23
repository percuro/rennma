import { addDays, mondayOf } from '../../lib/dates';
import { focusReason } from '../../lib/plan';
import type { Focus } from '../../lib/types';
import { useFormat } from '../../hooks/useFormat';
import { useSession } from '../../hooks/useSession';
import { useT } from '../../i18n';
import { Options } from '../../components/Options';
import { RaceFields } from '../../components/RaceFields';
import { Rules } from '../../components/Rules';
import { Choice } from './Choice';
import type { StepProps } from './Step';

/** Towards a race, or some weeks with a focus. */
export function AimStep({ setup, draft, setDraft }: StepProps) {
  const s = useT().plan.setup;
  const me = useSession();
  return (
    <>
      <Options
        label={s.goal}
        name="aim"
        quiet
        value={draft.race ? 'race' : 'free'}
        options={[
          { value: 'race', title: s.withRace, text: s.withRaceText },
          { value: 'free', title: s.withoutRace, text: s.withoutRaceText },
        ]}
        onChange={(aim) => setDraft({ ...draft, race: aim === 'race' })}
      />
      {draft.race
        ? <RaceFields setup={setup} value={draft.goal} min={addDays(me.today, 1)} max={addDays(me.today, 730)} onChange={(goal) => setDraft({ ...draft, goal })} />
        : <BlockFields setup={setup} draft={draft} setDraft={setDraft} />}
      <p className="hint m-0">{!draft.race && setup.goal ? s.goalStays(setup.goal.name) : s.sideRaces}</p>
    </>
  );
}

function BlockFields({ setup, draft, setDraft }: StepProps) {
  const t = useT();
  const f = useFormat();
  const me = useSession();
  const s = t.plan.setup;
  const { block } = draft;
  const { suggestion } = setup;
  const change = (values: Partial<typeof block>) => setDraft({ ...draft, block: { ...block, ...values } });
  const weeksOf = (focus: Focus) => setup.focuses.find((entry) => entry.focus === focus)?.weeks ?? null;
  const name = t.plan.focuses[block.focus].name;
  const why = setup.focuses.find((entry) => entry.focus === block.focus)?.why;
  const reason = focusReason(suggestion, t);
  const nextMonday = addDays(mondayOf(me.today), 7);
  return (
    <>
      <label className="field">
        <span>{s.sport}</span>
        <select value={block.sport} onChange={(e) => change({ sport: e.target.value })}>
          {Object.keys(setup.sports).map((sport) => <option key={sport} value={sport}>{s.sports[sport] ?? sport}</option>)}
        </select>
      </label>
      <Options
        label={s.focus}
        name="focus"
        value={block.focus}
        options={setup.focuses.map(({ focus }) => ({
          value: focus,
          title: t.plan.focuses[focus].name,
          text: t.plan.focuses[focus].text,
          badge: focus === suggestion.focus ? t.plan.block.suggested : undefined,
        }))}
        // Its usual length comes with it, unless there is no end anyway
        onChange={(focus) => change({ focus, weeks: block.weeks === null ? null : weeksOf(focus) })}
      >
        {reason && <p className="hint">{reason}</p>}
      </Options>
      {why && (
        <details className="known">
          <summary>{s.known(name)}</summary>
          <Rules rules={[why]} />
        </details>
      )}
      <Choice label={s.length} hint={block.weeks === null ? s.lengthRenews(setup.renew_weeks) : s.lengthUsual(name, weeksOf(block.focus) ?? block.weeks)}>
        {setup.block_weeks.map((weeks) => (
          <button key={weeks} type="button" className="chip" aria-pressed={block.weeks === weeks} onClick={() => change({ weeks })}>{t.plan.block.weeks(weeks)}</button>
        ))}
        <button type="button" className="chip" aria-pressed={block.weeks === null} onClick={() => change({ weeks: null })}>{t.plan.block.renews}</button>
      </Choice>
      <Choice label={s.start}>
        <button type="button" className="chip" aria-pressed={block.start === 'this_week'} onClick={() => change({ start: 'this_week' })}>{s.startThis}</button>
        <button type="button" className="chip" aria-pressed={block.start === 'next_week'} onClick={() => change({ start: 'next_week' })}>{s.startNext(f.dayMonth(nextMonday))}</button>
      </Choice>
    </>
  );
}
