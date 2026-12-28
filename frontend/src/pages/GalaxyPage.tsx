import { Link } from 'react-router-dom';
import { GalaxyView } from '../galaxy/GalaxyView';
import { useSession } from '../hooks/useSession';
import { useWorkouts } from '../hooks/useTraining';
import { useT } from '../i18n';
import { HISTORY_PATH } from '../lib/galaxyAddress';
import { GarminNotice } from '../components/GarminNotice';
import { ChevronLeftIcon } from '../components/Icons';
import { queryState } from '../components/queryState';
import '../styles/galaxy.css';

/** All workouts of the person as a galaxy; without any it is an ordinary page that says why. */
export function GalaxyPage() {
  const t = useT();
  const { today } = useSession();
  const query = useWorkouts();
  const workouts = query.data?.workouts;
  if (workouts && workouts.length > 0) return <GalaxyView workouts={workouts} today={today} />;
  return (
    <>
      <Link className="back" to={HISTORY_PATH} viewTransition><ChevronLeftIcon />{t.history.title}</Link>
      <div className="page-head"><h1>{t.galaxy.title}</h1></div>
      {queryState([query], !!workouts) ?? <><p className="subtle">{t.galaxy.empty}</p><GarminNotice /></>}
    </>
  );
}
