import { errorText } from '../lib/api';
import { useRate } from '../hooks/useBalance';
import { useT } from '../i18n';
import { useFeedback } from './feedback-context';

interface ExertionProps {
  id: number;
  value: number | null;
  onDone?: () => void;
}

/** How hard a session felt, 0 to 10. The number chosen before, tapped again, takes it back. */
export function Exertion({ id, value, onDone }: ExertionProps) {
  const t = useT();
  const e = t.balance.exertion;
  const { toast } = useFeedback();
  const rate = useRate(id);
  const pick = (n: number) =>
    rate.mutate(n === value ? null : n, {
      onSuccess: () => {
        toast(n === value ? t.common.deleted : e.saved);
        onDone?.();
      },
    });
  return (
    <div role="group" aria-label={e.ask}>
      <p className="m-0" aria-hidden="true"><strong>{e.ask}</strong></p>
      <div className="grade ten">
        {Array.from({ length: 11 }, (_, n) => (
          <button key={n} type="button" className="chip" aria-pressed={value === n} aria-label={e.of(n)} disabled={rate.isPending} onClick={() => pick(n)}>{n}</button>
        ))}
      </div>
      <p className="grade-ends" aria-hidden="true"><span>{e.least}</span><span>{e.most}</span></p>
      {rate.isError && <p className="error" role="alert">{errorText(rate.error)}</p>}
    </div>
  );
}
