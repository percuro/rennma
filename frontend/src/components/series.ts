import type { CSSProperties } from 'react';
import type { SportGroup } from '../lib/types';

/** The colour of each group in every chart, always the same one; null = hatched (design language, "Diagrammfarben"). */
export const SERIES: Record<SportGroup, string | null> = {
  swim: '--series-1',
  bike: '--series-2',
  run: '--series-3',
  strength: '--series-4',
  other: null,
};

/** In this order from the baseline up, and in the legend. */
export const GROUPS = Object.keys(SERIES) as SportGroup[];

export const seriesStyle = (group: SportGroup): CSSProperties | undefined =>
  SERIES[group] ? ({ '--c': `var(${SERIES[group]})` } as CSSProperties) : undefined;
