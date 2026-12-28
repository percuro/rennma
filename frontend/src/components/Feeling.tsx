import { useT } from '../i18n';

interface FeelingProps {
  value: number | null;
  disabled?: boolean;
  onPick: (feeling: number) => void;
}

/** How one feels today, in one tap: five steps, the ends named below. */
export function Feeling({ value, disabled, onPick }: FeelingProps) {
  const r = useT().recovery;
  return (
    <div role="group" aria-label={r.feel}>
      <p className="m-0" aria-hidden="true">{r.feel}</p>
      <div className="grade">
        {[1, 2, 3, 4, 5].map((n) => (
          <button key={n} type="button" className="chip" aria-pressed={value === n} aria-label={`${n}: ${r.feelings[n - 1]}`} disabled={disabled} onClick={() => onPick(n)}>{n}</button>
        ))}
      </div>
      <p className="grade-ends" aria-hidden="true"><span>{r.feelings[0]}</span><span>{r.feelings[4]}</span></p>
    </div>
  );
}
