import { useState, type CSSProperties } from 'react';
import { Link } from 'react-router-dom';
import { useT } from '../i18n';
import { useFormat } from '../hooks/useFormat';
import { ChevronRightIcon } from '../components/Icons';
import { galaxyAddress } from '../lib/galaxyAddress';
import { hours } from '../lib/training';
import { LEVEL_COLOURS, type Star } from './space';

const STEP = 60;

/** The same workouts as rows, the newest first; each opens its page. */
export function WorkoutList({ stars }: { stars: Star[] }) {
  const t = useT();
  const f = useFormat();
  const [rows, setRows] = useState(STEP);
  if (stars.length === 0) return <p>{t.galaxy.none}</p>;
  const left = stars.length - rows;
  return (
    <>
      <ul className="group">
        {stars.slice(-rows).reverse().map(({ workout, level }) => (
          <li key={workout.id}>
            <Link className="row" to={`/activities/${workout.id}`} state={{ from: galaxyAddress({ list: true }) }}>
              <i className="star-dot" style={{ '--c': LEVEL_COLOURS[level] } as CSSProperties} />
              <span className="main">
                <span className="title">{t.sports.groups[workout.sport]}, {t.galaxy.levels[level]}</span>
                <span className="meta">{f.date(workout.date)} · {t.chart.hours(hours(workout.minutes * 60))}{workout.km ? ` · ${f.decimal(workout.km, 1)} km` : ''}</span>
              </span>
              <ChevronRightIcon />
            </Link>
          </li>
        ))}
      </ul>
      {left > 0 && <button type="button" className="gx-wide" onClick={() => setRows(rows + STEP)}>{t.galaxy.more(f.number(left))}</button>}
    </>
  );
}
