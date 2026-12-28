import { errorText } from '../lib/api';
import type { Garmin } from '../lib/types';
import { useFormat } from '../hooks/useFormat';
import { useGarmin, useSyncNow } from '../hooks/useGarmin';
import { useSession } from '../hooks/useSession';
import { useT } from '../i18n';
import { SyncIcon } from './Icons';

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
