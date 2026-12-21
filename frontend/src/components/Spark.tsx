interface SparkProps {
  /** null = no value that day: the line goes on to the next one */
  values: (number | null)[];
  /** Every value in words, for screen readers */
  words: string[];
}

/** A line without axes for how a value went; the last point is marked. */
export function Spark({ values, words }: SparkProps) {
  const points = values.flatMap((value, index) => (value === null ? [] : [[index, value] as const]));
  const all = points.map(([, value]) => value);
  const [min, span] = [Math.min(...all), Math.max(...all) - Math.min(...all) || 1];
  const at = ([index, value]: readonly [number, number]) =>
    `${((index / Math.max(1, values.length - 1)) * 100).toFixed(1)},${(26 - ((value - min) / span) * 22).toFixed(1)}`;
  return (
    <>
      <ul className="sr-only">{words.map((word) => <li key={word}>{word}</li>)}</ul>
      {points.length > 1 && (
        <svg className="spark large" viewBox="0 0 100 30" preserveAspectRatio="none" aria-hidden="true">
          <polyline points={points.map(at).join(' ')} />
          <path className="last" d={`M${at(points.at(-1)!).replace(',', ' ')}h0.01`} />
        </svg>
      )}
    </>
  );
}
