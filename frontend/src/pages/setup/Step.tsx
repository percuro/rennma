import type { PlanSetup } from '../../lib/types';
import { AimStep } from './AimStep';
import type { Draft, Step as StepName } from './draft';
import { LimitsStep } from './LimitsStep';
import { MeansStep } from './MeansStep';
import { TimeStep } from './TimeStep';

export interface StepProps {
  setup: PlanSetup;
  draft: Draft;
  setDraft: (draft: Draft) => void;
}

const STEP = { goal: AimStep, means: MeansStep, time: TimeStep, thresholds: LimitsStep };

/** One of the four things a plan is made from. */
export function Step({ step, ...props }: StepProps & { step: StepName }) {
  const Fields = STEP[step];
  return <Fields {...props} />;
}
