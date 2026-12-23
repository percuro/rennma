import { useId, type CSSProperties, type KeyboardEvent, type MouseEvent } from 'react';
import type { Rung } from '../lib/types';
import { loadSize, recoverySize, standing, turn } from '../lib/dna';
import { seriesStyle } from './series';

interface HelixProps {
  days: Rung[];
  /** On a phone it stands, the newest day on top; in a wide window it lies, the newest day on the right */
  upright: boolean;
  selected: number;
  onSelect: (index: number) => void;
  label: string;
  /** The selected day in words */
  words: string;
}

const LONG = 1120;
const n1 = (value: number) => Math.round(value * 10) / 10;

/** The two strands of the training DNA. A day is a rung between its load and its recovery. */
export function Helix({ days, upright, selected, onSelect, label, words }: HelixProps) {
  const hatch = useId();
  const count = days.length;
  const few = count <= 31;
  const step = upright ? (few ? 20 : 11) : LONG / count;
  const swing = upright ? 50 : few ? 84 : 66;
  const most = Math.min(13, step * 0.46);
  const long = count * step;
  const broad = 2 * (swing + most + 3);
  const hardest = Math.max(...days.map((rung) => rung.load ?? 0));

  const at = (moment: number, side: 1 | -1): [number, number] => {
    const across = broad / 2 + side * turn(moment, days).across * swing;
    return upright ? [n1(across), n1((count - moment) * step)] : [n1(moment * step), n1(across)];
  };
  const line = (from: number, side: 1 | -1) =>
    `M${[0, 0.25, 0.5, 0.75, 1].map((part) => at(from + part, side).join(' ')).join('L')}`;
  // How much of its colour a part keeps: what is behind is paler
  const near = (index: number, side: 1 | -1) => ({ '--near': `${Math.round(58 + 34 * side * turn(index + 0.5, days).depth)}%` }) as CSSProperties;

  const layer = (front: boolean) => days.map((rung, index) => {
    const load = turn(index + 0.5, days).depth >= 0 === front;
    const [side, there] = load ? ([1, rung.load !== null] as const) : ([-1, rung.hrv_place !== null] as const);
    return there ? { index, rung, side, load, spot: at(index + 0.5, side) } : null;
  }).filter((part) => part !== null);

  const pick = (event: MouseEvent<HTMLDivElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    const part = upright ? 1 - (event.clientY - box.top) / box.height : (event.clientX - box.left) / box.width;
    onSelect(Math.max(0, Math.min(count - 1, Math.floor(part * count))));
  };
  const keys = (event: KeyboardEvent) => {
    const to = { ArrowRight: selected + 1, ArrowUp: selected + 1, ArrowLeft: selected - 1, ArrowDown: selected - 1, PageUp: selected + 7, PageDown: selected - 7, Home: 0, End: count - 1 }[event.key];
    if (to === undefined) return;
    event.preventDefault();
    onSelect(Math.max(0, Math.min(count - 1, to)));
  };
  const bar = upright ? { x: 0, y: (count - 1 - selected) * step, width: broad, height: step } : { x: selected * step, y: 0, width: step, height: broad };

  return (
    <div
      className="helix" role="slider" tabIndex={0} aria-label={label} aria-orientation={upright ? 'vertical' : 'horizontal'}
      aria-valuemin={0} aria-valuemax={count - 1} aria-valuenow={selected} aria-valuetext={words}
      onClick={pick} onKeyDown={keys} onPointerMove={(event) => event.pointerType === 'mouse' && pick(event)}
    >
      <svg viewBox={upright ? `0 0 ${broad} ${long}` : `0 0 ${long} ${broad}`} width={upright ? broad : undefined} height={upright ? long : undefined} aria-hidden="true">
        <defs>
          <pattern id={hatch} width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="4" height="4" className="ground" /><rect width="1.75" height="4" className="hatch" /></pattern>
        </defs>
        <rect className="picked" {...bar} rx={Math.min(8, step / 2)} />
        {days.map((rung, index) => {
          const [load, recovery] = [at(index + 0.5, 1), at(index + 0.5, -1)];
          const middle = [(load[0] + recovery[0]) / 2, (load[1] + recovery[1]) / 2];
          return (
            <g key={rung.day} className="rung">
              {rung.load !== null && <path d={`M${load.join(' ')}L${middle.join(' ')}`} />}
              {rung.hrv_place !== null && <path d={`M${recovery.join(' ')}L${middle.join(' ')}`} style={{ strokeWidth: rung.sleep_seconds === null ? undefined : n1(Math.max(1, Math.min(most, (rung.sleep_seconds / 3600 - 4) * 1.1))) }} />}
            </g>
          );
        })}
        {[false, true].map((front) => {
          const parts = layer(front);
          return (
            <g key={String(front)}>
              {parts.map(({ index, side }) => <path key={index} className="strand" d={line(index, side)} style={near(index, side)} />)}
              {parts.map(({ index, rung, load, spot: [cx, cy] }) => {
                if (!load) {
                  const low = standing(rung.hrv_place!) === 'below';
                  return <circle key={index} className={low ? 'recovery low' : 'recovery'} cx={cx} cy={cy} r={n1(Math.max(2.5, most * recoverySize(rung.hrv_place!)))} />;
                }
                if (!rung.load) return <circle key={index} className="rest" cx={cx} cy={cy} r={n1(Math.max(2, most * 0.24))} />;
                const other = !rung.group || rung.group === 'other';
                return <circle key={index} className="load" cx={cx} cy={cy} r={n1(Math.max(2.5, most * loadSize(rung.load, hardest)))} style={other ? { fill: `url(#${hatch})` } : seriesStyle(rung.group!)} />;
              })}
            </g>
          );
        })}
      </svg>
    </div>
  );
}
