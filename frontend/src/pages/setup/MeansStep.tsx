import type { Modality } from '../../lib/types';
import { useFormat } from '../../hooks/useFormat';
import { useT, type Messages } from '../../i18n';
import { ArrowUpIcon } from '../../components/Icons';
import { Choice } from './Choice';
import type { MeansRow } from './draft';
import type { StepProps } from './Step';

const MONTHS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12];

/** The sports, the preferred one first; what is chosen can be limited to months and to a number a week. */
export function MeansStep({ draft, setDraft }: StepProps) {
  const t = useT();
  const s = t.plan.setup;
  const { rows } = draft;
  const setRows = (next: MeansRow[]) => setDraft({ ...draft, rows: next });
  const change = (modality: Modality, values: Partial<MeansRow>) => setRows(rows.map((entry) => (entry.modality === modality ? { ...entry, ...values } : entry)));
  const toggle = (entry: MeansRow) => {
    // What is chosen stands above the rest, in the order of preference
    const rest = rows.filter((other) => other !== entry);
    const next = { ...entry, on: !entry.on };
    setRows([...rest.filter((other) => other.on), next, ...rest.filter((other) => !other.on)]);
  };
  const up = (index: number) => {
    const next = [...rows];
    [next[index - 1], next[index]] = [next[index], next[index - 1]];
    setRows(next);
  };
  return (
    <>
      <p className="hint m-0">{s.meansHint}</p>
      <ul className="list means">
        {rows.map((entry, index) => {
          const name = t.plan.modalities[entry.modality];
          return (
            <li key={entry.modality}>
              <div className="means-head">
                <label className="check">
                  <input type="checkbox" checked={entry.on} onChange={() => toggle(entry)} />
                  <span>{name}</span>
                </label>
                {entry.on && index > 0 && <button type="button" className="icon-button" aria-label={s.up(name)} onClick={() => up(index)}><ArrowUpIcon /></button>}
              </div>
              {entry.on && (
                <details>
                  <summary><span>{s.limits}<span className="sr-only">, {name}</span>: {summary(entry, t)}</span></summary>
                  <div className="form">
                    <label className="check">
                      <input type="checkbox" checked={entry.months !== null} onChange={(e) => change(entry.modality, { months: e.target.checked ? [] : null })} />
                      <span>{s.onlyMonths}</span>
                    </label>
                    {entry.months !== null && <Months entry={entry} change={(months) => change(entry.modality, { months })} />}
                    <div className="grid-2">
                      <label className="field">
                        <span>{s.min}</span>
                        <select value={entry.min_sessions} onChange={(e) => change(entry.modality, { min_sessions: Number(e.target.value) })}>
                          {[0, 1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n || s.noLimit}</option>)}
                        </select>
                      </label>
                      <label className="field">
                        <span>{s.max}</span>
                        <select value={entry.max_sessions ?? ''} onChange={(e) => change(entry.modality, { max_sessions: e.target.value ? Number(e.target.value) : null })}>
                          <option value="">{s.noLimit}</option>
                          {[1, 2, 3, 4, 5, 6, 7].map((n) => <option key={n} value={n}>{n}</option>)}
                        </select>
                      </label>
                    </div>
                  </div>
                </details>
              )}
            </li>
          );
        })}
      </ul>
    </>
  );
}

function summary(entry: MeansRow, t: Messages): string {
  const s = t.plan.setup;
  const { min_sessions: min, max_sessions: max } = entry;
  return [entry.months === null ? s.allYear : s.onlyMonths, min > 0 && `≥ ${min}`, max !== null && `≤ ${max}`].filter(Boolean).join(', ');
}

function Months({ entry, change }: { entry: MeansRow; change: (months: number[]) => void }) {
  const t = useT();
  const f = useFormat();
  const months = entry.months ?? [];
  return (
    <Choice label={t.plan.setup.months}>
      {MONTHS.map((month) => {
        const on = months.includes(month);
        const iso = `2026-${String(month).padStart(2, '0')}-01`;
        return (
          <button key={month} type="button" className="chip" aria-pressed={on} onClick={() => change(on ? months.filter((other) => other !== month) : [...months, month].sort((a, b) => a - b))}>
            {f.monthShort(iso)}<span className="sr-only">, {f.month(iso).split(' ')[0]}</span>
          </button>
        );
      })}
    </Choice>
  );
}
