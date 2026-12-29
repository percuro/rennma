import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { useGarmin } from '../hooks/useGarmin';
import { useT } from '../i18n';
import { AlertIcon } from './Icons';

const KEY_PAGE = '/profile?open=garmin';

function Notice({ children, action }: { children: ReactNode; action: string }) {
  return (
    <div className="notice">
      <AlertIcon />
      <p>{children}</p>
      <Link className="button small" to={KEY_PAGE}>{action}</Link>
    </div>
  );
}

/** Above a page: what keeps new activities from coming, and how to put it right. Nothing when all is well. */
export function GarminNotice() {
  const g = useT().garmin;
  const garmin = useGarmin().data;
  if (!garmin) return null;
  if (garmin.state === 'none') return garmin.activities > 0 ? <Notice action={g.connect}>{g.keepsData(garmin.activities)}</Notice> : <Connect />;
  if (garmin.state === 'expired') return <Notice action={g.renew}>{g.expired}</Notice>;
  if (garmin.state === 'refused') return <Notice action={g.renew}>{garmin.error === 'garmin_key_unreadable' ? g.unreadable : g.refused}</Notice>;
  if (garmin.expires_soon) return <Notice action={g.renew}>{g.expiresSoon(garmin.days_left ?? 0)}</Notice>;
  return null;
}

/** The first visit: one card that says what a key is for. */
function Connect() {
  const g = useT().garmin;
  return (
    <section className="card feature connect">
      <h2>{g.connectTitle}</h2>
      <p>{g.connectText}</p>
      <p className="subtle small">{g.without}</p>
      <div className="button-row"><Link className="button primary" to={KEY_PAGE}>{g.connect}</Link></div>
    </section>
  );
}
