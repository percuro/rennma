import { lazy, Suspense } from 'react';
import { loadChunk } from '../../app/lazy';
import type { Plan } from '../../lib/types';

const MissedSession = lazy(() => loadChunk(() => import('./Gaps')).then((m) => ({ default: m.MissedSession })));

/** Yesterday's session, if it stayed undone. Seldom there, so it is loaded only then. */
export function Missed({ plan }: { plan: Plan | null }) {
  return plan?.missed ? <Suspense fallback={null}><MissedSession missed={plan.missed} /></Suspense> : null;
}
