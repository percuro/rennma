import type { ReactNode } from 'react';
import { Link, useLocation } from 'react-router-dom';
import type { ActivityRow, SportGroup } from '../lib/types';
import { useFormat } from '../hooks/useFormat';
import { useT } from '../i18n';
import { distance, duration, kindName } from '../lib/training';
import { BikeIcon, ChevronRightIcon, DumbbellIcon, PulseIcon, ShoeIcon, WavesIcon } from './Icons';
import { SERIES, seriesStyle } from './series';

const ICON: Record<SportGroup, () => ReactNode> = {
  swim: WavesIcon,
  bike: BikeIcon,
  run: ShoeIcon,
  strength: DumbbellIcon,
  other: PulseIcon,
};

/** The sport as an icon in the colour it has in the charts; its name always stands beside it. */
export function SportMark({ group }: { group: SportGroup }) {
  const Icon = ICON[group];
  return <span className={SERIES[group] ? 'series-mark' : 'series-mark other'} style={seriesStyle(group)}><Icon /></span>;
}

/** An activity in a list; the whole row opens it. */
export function ActivityLine({ activity }: { activity: ActivityRow }) {
  const t = useT();
  const f = useFormat();
  const { pathname, search } = useLocation();
  return (
    <li>
      <Link className="row" to={`/activities/${activity.id}`} state={{ from: pathname + search }} viewTransition>
        <SportMark group={activity.group} />
        <span className="main">
          <span className="title">{kindName(activity, t)}</span>
          <div className="meta">
            {f.day(activity.started_local)}
            {activity.meters !== null && ` · ${distance(activity.meters, activity.group, f)}`}
          </div>
        </span>
        <span className="tail">{duration(activity.seconds)}</span>
        <ChevronRightIcon />
      </Link>
    </li>
  );
}
