import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { errorText } from '../lib/api';
import type { Garmin } from '../lib/types';
import { useFormat } from '../hooks/useFormat';
import { useGarmin, useSyncNow } from '../hooks/useGarmin';
import { useSession } from '../hooks/useSession';
import { useT } from '../i18n';
import { AlertIcon, SyncIcon } from './Icons';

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
      <div className="button-row"><Link className="button primary" to={KEY_PAGE}>{g.connect}</Link></div>
    </section>
  );
}

function stateLine(garmin: Garmin, g: ReturnType<typeof useT>['garmin'], when: (utc: string) => string, date: (iso: string) => string): string {
  if (garmin.importing && !garmin.error) return g.importing(garmin.activities, garmin.first_day && date(garmin.first_day));
  if (garmin.busy) return g.syncing;
  return garmin.last_sync_at ? g.synced(when(garmin.last_sync_at)) : g.never;
}

/** When the numbers on this page were last fetched, why they may be old, and "Sync now". */
export function SyncLine() {
  const t = useT();
  const g = t.garmin;
  const f = useFormat();
  const me = useSession();
  const garmin = useGarmin().data;
  const sync = useSyncNow();
  if (!garmin || garmin.state === 'none') return null;
  const working = garmin.state === 'ok' && garmin.busy;
  return (
    <div className="sync">
      <p role="status" className={working ? 'working' : undefined}>
        <SyncIcon />
        {stateLine(garmin, g, (utc) => f.recent(utc, me.today), f.date)}
      </p>
      {garmin.state === 'ok' && garmin.error && (
        <p>
          {(t.errors[garmin.error] ?? t.errors.garmin_failed)({})}
          {garmin.importing && ` ${g.importPaused(garmin.activities)}`}
        </p>
      )}
      {sync.isError && <p className="error" role="alert">{errorText(sync.error)}</p>}
      {garmin.state === 'ok' && (
        <button type="button" className="button small quiet" onClick={() => sync.mutate()} disabled={working || sync.isPending}>{g.syncNow}</button>
      )}
    </div>
  );
}
