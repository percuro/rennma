import { useT } from '../../i18n';
import type { StepProps } from './Step';

/** The person's own thresholds; none is needed. */
export function LimitsStep({ setup, draft, setDraft }: StepProps) {
  const s = useT().plan.setup;
  const { limits } = draft;
  const stale = setup.profile?.stale ?? [];
  const change = (values: Partial<typeof limits>) => setDraft({ ...draft, limits: { ...limits, ...values } });
  return (
    <>
      <p className="hint m-0">{s.thresholdsHint}</p>
      <div className="grid-2 bottom">
        <Limit label={s.heartRate} value={limits.heart_rate} number={[90, 220]} onChange={(heart_rate) => change({ heart_rate })} />
        <Limit label={s.power} value={limits.power} number={[50, 600]} stale={stale.includes('power')} onChange={(power) => change({ power })} />
        <Limit label={s.runPace} value={limits.run_pace} stale={stale.includes('run_pace')} onChange={(run_pace) => change({ run_pace })} />
        <Limit label={s.swimPace} value={limits.swim_pace} stale={stale.includes('swim_pace')} onChange={(swim_pace) => change({ swim_pace })} />
      </div>
    </>
  );
}

function Limit({ label, value, number, stale, onChange }: { label: string; value: string; number?: [number, number]; stale?: boolean; onChange: (value: string) => void }) {
  const t = useT();
  return (
    <label className="field">
      <span>{label}</span>
      {number
        ? <input type="number" inputMode="numeric" min={number[0]} max={number[1]} value={value} onChange={(e) => onChange(e.target.value)} />
        : <input value={value} maxLength={5} placeholder="0:00" onChange={(e) => onChange(e.target.value)} />}
      {stale && <span className="hint">{t.plan.setup.stale}</span>}
    </label>
  );
}
