import type { ReactNode } from 'react';

/** A question that chips answer. week: seven narrow ones, always in one row. */
export function Choice({ label, week, hint, children }: { label: string; week?: boolean; hint?: string; children: ReactNode }) {
  return (
    <div role="group" aria-label={label} className="field">
      <span aria-hidden="true">{label}</span>
      <div className={week ? 'chips week' : 'chips'}>{children}</div>
      {hint && <span className="hint">{hint}</span>}
    </div>
  );
}
