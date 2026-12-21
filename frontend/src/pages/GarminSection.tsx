import { useEffect, useRef, useState, type FormEvent } from 'react';
import { useLocation } from 'react-router-dom';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { apiFetch, errorText } from '../lib/api';
import { addDays } from '../lib/dates';
import type { Garmin } from '../lib/types';
import { GARMIN_KEY, useGarmin } from '../hooks/useGarmin';
import { useFormat } from '../hooks/useFormat';
import { useSession } from '../hooks/useSession';
import { useFeedback } from '../components/feedback-context';
import { SyncLine } from '../components/GarminState';
import { queryState } from '../components/queryState';
import { useT } from '../i18n';

/** Garmin gives a key for a year at most (backend: MAX_KEY_DAYS) */
const KEY_DAYS = 366;

/** Profile → Garmin: the person's own key with the day it ends. The key itself is never shown again. */
export function GarminSection() {
  const t = useT();
  const g = t.garmin;
  const f = useFormat();
  const garmin = useGarmin();
  const { hash } = useLocation();
  const section = useRef<HTMLElement>(null);
  const [open, setOpen] = useState<'key' | 'date' | null>(null);
  // Reached from a notice on another page
  useEffect(() => {
    if (hash === '#garmin') section.current?.scrollIntoView();
  }, [hash]);
  const data = garmin.data;
  const connected = !!data && data.state !== 'none';
  return (
    <section className="card garmin" id="garmin" ref={section} aria-labelledby="garmin-title">
      <div className="top">
        <h2 id="garmin-title">{g.title}</h2>
        {data?.state === 'ok' && <span className="badge ok">{g.connected}</span>}
      </div>
      {queryState([garmin], !!data)}
      {data && !connected && (
        <>
          <p>{g.connectText}</p>
          {data.activities > 0 && <p className="subtle small">{g.keepsData(data.activities)}</p>}
          <KeyForm />
        </>
      )}
      {data && connected && (
        <>
          <State garmin={data} />
          {data.hint && data.expires_on && <p>{g.endsWith(data.hint, f.date(data.expires_on))}</p>}
          <SyncLine />
          {open === 'key' && <KeyForm onClose={() => setOpen(null)} />}
          {open === 'date' && <DateForm garmin={data} onClose={() => setOpen(null)} />}
          {open === null && (
            <div className="button-row">
              <button type="button" className={data.state === 'ok' ? 'button' : 'button primary'} onClick={() => setOpen('key')}>{g.replace}</button>
              <button type="button" className="button" onClick={() => setOpen('date')}>{g.changeDate}</button>
              <RemoveKey />
            </div>
          )}
        </>
      )}
    </section>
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
    <form className="form" onSubmit={submit}>
      <p className="subtle small m-0">
        {g.howTo} <a href="https://connect.garmin.com/" target="_blank" rel="noreferrer">{g.openGarmin}</a>
      </p>
      <label className="field">
        <span>{g.key}</span>
        <input type="password" value={key} onChange={(e) => setKey(e.target.value)} autoComplete="off" spellCheck={false} required minLength={8} maxLength={4000} />
      </label>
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
    <form className="form" onSubmit={submit}>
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
  });
  const onRemove = async () => {
    if (await confirm(g.removeConfirm, { confirmLabel: g.remove })) remove.mutate();
  };
  return (
    <>
      <button type="button" className="button quiet" onClick={onRemove} disabled={remove.isPending}>{g.remove}</button>
      {remove.isError && <p className="error" role="alert">{errorText(remove.error)}</p>}
    </>
  );
}
