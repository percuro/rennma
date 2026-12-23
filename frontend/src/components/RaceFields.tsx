import { formatName } from '../lib/plan';
import type { PlanSetup } from '../lib/types';
import { useT } from '../i18n';

export interface RaceValues {
  sport: string;
  format: string;
  day: string;
  name: string;
}

/** Which race and when: the same questions for the goal and for a race on the way. */
export function RaceFields<T extends RaceValues>({ setup, value, min, max, onChange }: { setup: PlanSetup; value: T; min: string; max: string; onChange: (value: T) => void }) {
  const t = useT();
  const s = t.plan.setup;
  return (
    <>
      <div className="grid-2">
        <label className="field">
          <span>{s.sport}</span>
          <select value={value.sport} onChange={(e) => onChange({ ...value, sport: e.target.value, format: setup.sports[e.target.value][0] })}>
            {Object.keys(setup.sports).map((sport) => <option key={sport} value={sport}>{s.sports[sport] ?? sport}</option>)}
          </select>
        </label>
        <label className="field">
          <span>{s.format}</span>
          <select value={value.format} onChange={(e) => onChange({ ...value, format: e.target.value })}>
            {setup.sports[value.sport].map((format) => <option key={format} value={format}>{formatName(value.sport, format, t)}</option>)}
          </select>
        </label>
      </div>
      <label className="field">
        <span>{s.day}</span>
        <input type="date" required value={value.day} min={min} max={max} onChange={(e) => onChange({ ...value, day: e.target.value })} />
      </label>
      <label className="field">
        <span>{s.name}</span>
        <input value={value.name} maxLength={80} placeholder={s.nameHint} onChange={(e) => onChange({ ...value, name: e.target.value })} />
      </label>
    </>
  );
}
