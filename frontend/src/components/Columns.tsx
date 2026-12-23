import type { CSSProperties } from 'react';
import type { SportGroup } from '../lib/types';
import { useT } from '../i18n';
import { GROUPS, SERIES, seriesStyle } from './series';

export interface Column {
  key: string;
  /** Below the column: "Mo", "49" */
  axis: string;
  /** The end of a longer word below it, left out where twelve do not fit side by side: "D" + "ez" */
  axisRest?: string;
  /** Above it; left out where it would repeat what the text beside the chart says */
  value?: string;
  /** The running day, week or month */
  now?: boolean;
  /** The column in words, for screen readers and on hovering: "Montag, 14. Dezember: Schwimmen 0:45" */
  words: string;
  parts: { value: number; group?: SportGroup; quiet?: boolean }[];
  /** What it was to be: a dashed outline behind the column */
  target?: number;
}

/** Room in the stack for the 2 px between its parts */
const GAPS = '10px';

/**
 * Columns from one baseline, stacked by group of sports. The marks are hidden from screen readers,
 * which get every column as a sentence instead.
 */
export function Columns({ columns, plot = '6rem', label }: { columns: Column[]; plot?: string; label: string }) {
  const max = Math.max(1, ...columns.flatMap((column) => [column.target ?? 0, column.parts.reduce((sum, part) => sum + part.value, 0)]));
  const style = { '--plot': plot, '--unit': `calc((${plot} - ${GAPS}) / ${max})` } as CSSProperties;
  return (
    <figure className="m-0">
      <ol className="columns" style={style} aria-label={label}>
        {columns.map((column) => (
          <li key={column.key} className={column.now ? 'now' : undefined} title={column.words}>
            <span className="sr-only">{column.words}</span>
            <span className="value" aria-hidden="true">{column.value}</span>
            <div className="stack" aria-hidden="true">
              {!!column.target && <i className="target" style={{ '--v': column.target } as CSSProperties} />}
              {column.parts.filter((part) => part.value > 0).map((part, index) => (
                <i
                  key={part.group ?? index}
                  className={part.quiet ? 'quiet' : part.group && !SERIES[part.group] ? 'other' : undefined}
                  style={{ ...(part.group && seriesStyle(part.group)), '--v': part.value } as CSSProperties}
                />
              ))}
            </div>
            <span className="axis" aria-hidden="true">{column.axis}{column.axisRest && <span className="rest">{column.axisRest}</span>}</span>
          </li>
        ))}
      </ol>
    </figure>
  );
}

/** What the colours stand for; only the groups that are in the chart. */
export function Legend({ groups }: { groups: Iterable<SportGroup> }) {
  const t = useT();
  const shown = new Set(groups);
  return (
    <ul className="legend">
      {GROUPS.filter((group) => shown.has(group)).map((group) => (
        <li key={group}><i className={SERIES[group] ? undefined : 'other'} style={seriesStyle(group)} />{t.sports.groups[group]}</li>
      ))}
    </ul>
  );
}
