import { useState, type FormEvent } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { apiFetch, errorText } from '../../lib/api';
import { addDays } from '../../lib/dates';
import type { Garmin } from '../../lib/types';
import { GARMIN_KEY } from '../../hooks/useGarmin';
import { useFormat } from '../../hooks/useFormat';
import { useSession } from '../../hooks/useSession';
import { useFeedback } from '../../components/feedback-context';
import { CalendarIcon, KeyIcon, TrashIcon } from '../../components/Icons';
import { SettingRow } from '../../components/SettingRow';
import { SyncLine } from '../../components/GarminState';
import { useT } from '../../i18n';

/** Garmin gives a key for a year at most (backend: MAX_KEY_DAYS) */
const KEY_DAYS = 366;
/** What Garmin offers when the key is made; the day it ends follows from it */
const LIFETIMES = [30, 90, 180, 365];

/** The person's own key with the day it ends. The key itself is never shown again. */
export function GarminDetails({ garmin }: { garmin: Garmin }) {
  const g = useT().garmin;
  const f = useFormat();
  const spent = garmin.state === 'expired' || garmin.state === 'refused';
  // A key that no longer works: nothing else to do here than to enter a new one
  const [open, setOpen] = useState<'key' | 'date' | null>(spent ? 'key' : null);
  if (garmin.state === 'none') {
    return (
      <>
        {garmin.activities > 0 && <p className="subtle small">{g.keepsData(garmin.activities)}</p>}
        <KeyForm />
      </>
    );
  }
  return (
    <>
      <State garmin={garmin} />
      {garmin.hint && garmin.expires_on && <p>{g.endsWith(garmin.hint, f.date(garmin.expires_on))}</p>}
      <SyncLine />
      {open === 'key' && <KeyForm onClose={() => setOpen(null)} />}
      {open === 'date' && <DateForm garmin={garmin} onClose={() => setOpen(null)} />}
      {open === null && (
        <ul className="group">
          <SettingRow icon={<KeyIcon />} title={g.replace} value={g.replaceHint} onAct={() => setOpen('key')} />
          <SettingRow icon={<CalendarIcon />} title={g.changeDate} onAct={() => setOpen('date')} />
          <RemoveKey />
        </ul>
      )}
    </>
  );
}

function State({ garmin }: { garmin: Garmin }) {
  const g = useT().garmin;
  if (garmin.state === 'expired') return <p className="error">{g.expired}</p>;
  if (garmin.state === 'refused') return <p className="error">{garmin.error === 'garmin_key_unreadable' ? g.unreadable : g.refused}</p>;
  if (garmin.expires_soon) return <p className="soon">{g.expiresSoon(garmin.days_left ?? 0)}</p>;
  return null;
}

/** Saves a key with its date, or (key: null) only the date of the one that is here. */
function useSaveKey(onSaved: (state: Garmin) => void) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { key: string | null; expires_on: string }) =>
      apiFetch<Garmin>('/v1/garmin/key', { method: 'PUT', body: JSON.stringify(body) }),
    onSuccess: (state) => {
      queryClient.setQueryData(GARMIN_KEY, state);
      onSaved(state);
    },
  });
}

function KeyForm({ onClose }: { onClose?: () => void }) {
  const t = useT();
  const g = t.garmin;
  const { today } = useSession();
  const { toast } = useFeedback();
  const [key, setKey] = useState('');
  const [expires, setExpires] = useState('');
  const save = useSaveKey(() => {
    setKey('');
    setExpires('');
    toast(g.saved);
    onClose?.();
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    save.mutate({ key: key.trim(), expires_on: expires });
  };
  return (
    <form className="aside form" onSubmit={submit}>
      <div>
        <h3 className="label">{g.howTo}</h3>
        <ol className="guide">
          <li><a href="https://connect.garmin.com/" target="_blank" rel="noreferrer">{g.openGarmin}</a> {g.stepOpen}</li>
          <li>{g.stepCreate}</li>
          <li>{g.stepCopy}</li>
        </ol>
      </div>
      <label className="field">
        <span>{g.key}</span>
        <input type="password" value={key} onChange={(e) => setKey(e.target.value)} autoComplete="off" spellCheck={false} required minLength={8} maxLength={4000} />
      </label>
      <div role="group" aria-label={g.lifetime} className="field">
        <span aria-hidden="true">{g.lifetime}</span>
        <div className="chips">
          {LIFETIMES.map((days) => (
            <button key={days} type="button" className="chip" aria-pressed={expires === addDays(today, days)} onClick={() => setExpires(addDays(today, days))}>{g.days(days)}</button>
          ))}
        </div>
      </div>
      <ExpiryField value={expires} onChange={setExpires} />
      {save.isError && <p className="error m-0" role="alert">{errorText(save.error)}</p>}
      <div className="button-row">
        <button type="submit" className="button primary" disabled={save.isPending || key.trim().length < 8 || !expires}>{save.isPending ? g.saving : g.save}</button>
        {onClose && <button type="button" className="button quiet" onClick={onClose}>{t.common.cancel}</button>}
      </div>
    </form>
  );
}

function DateForm({ garmin, onClose }: { garmin: Garmin; onClose: () => void }) {
  const t = useT();
  const { toast } = useFeedback();
  const [expires, setExpires] = useState(garmin.expires_on ?? '');
  const save = useSaveKey(() => {
    toast(t.garmin.dateSaved);
    onClose();
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    save.mutate({ key: null, expires_on: expires });
  };
  return (
    <form className="aside form" onSubmit={submit}>
      <ExpiryField value={expires} onChange={setExpires} />
      {save.isError && <p className="error m-0" role="alert">{errorText(save.error)}</p>}
      <div className="button-row">
        <button type="submit" className="button primary" disabled={save.isPending || !expires}>{t.common.save}</button>
        <button type="button" className="button quiet" onClick={onClose}>{t.common.cancel}</button>
      </div>
    </form>
  );
}

function ExpiryField({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const g = useT().garmin;
  const { today } = useSession();
  return (
    <label className="field">
      <span>{g.expires}</span>
      <input type="date" value={value} onChange={(e) => onChange(e.target.value)} min={today} max={addDays(today, KEY_DAYS)} required />
    </label>
  );
}

function RemoveKey() {
  const g = useT().garmin;
  const { confirm, toast } = useFeedback();
  const queryClient = useQueryClient();
  const remove = useMutation({
    mutationFn: () => apiFetch<void>('/v1/garmin/key', { method: 'DELETE' }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: GARMIN_KEY });
      toast(g.removed);
    },
    onError: (error) => toast(errorText(error)),
  });
  const ask = async () => {
    if (await confirm(g.removeConfirm, { confirmLabel: g.remove, danger: true })) remove.mutate();
  };
  return <SettingRow icon={<TrashIcon />} title={g.remove} danger onAct={() => void ask()} disabled={remove.isPending} />;
}
