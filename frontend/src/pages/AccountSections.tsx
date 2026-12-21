import { useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError, apiFetch, apiUrl, errorText } from '../lib/api';
import type { ApiKey, ApiKeyCreated, DeviceSession } from '../lib/types';
import { ME_KEY } from '../hooks/useMe';
import { useFormat } from '../hooks/useFormat';
import { useMeta } from '../hooks/useMeta';
import { useSession } from '../hooks/useSession';
import { useFeedback } from '../components/feedback-context';
import { queryState } from '../components/queryState';
import { OidcButton } from '../components/OidcButton';
import { useOidcLabel } from '../hooks/useOidcLabel';
import { startOidc } from '../lib/oidc';
import { useT } from '../i18n';
import { API_KEYS_KEY } from '../hooks/useApiKeys';

/** The server wants a fresh login at the provider before this change (accounts without a password). */
function needsReauth(error: unknown): boolean {
  return error instanceof ApiError && error.code === 'reauth_required';
}

/** "Confirm with …": the provider asks for the login again and sends the browser back here. */
export function ReauthPrompt() {
  const a = useT().account;
  const provider = useOidcLabel();
  return (
    <div className="form">
      <p className="m-0" role="alert">{a.reauthNeeded(provider)}</p>
      <OidcButton action="confirm" primary body={() => ({ purpose: 'reauth', return_to: '/profile' })} />
    </div>
  );
}

export function ChangePassword() {
  const t = useT();
  const a = t.account;
  const me = useSession();
  const meta = useMeta();
  const hasPassword = me.has_password !== false;
  const { toast } = useFeedback();
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [repeat, setRepeat] = useState('');
  const [localError, setLocalError] = useState('');
  const queryClient = useQueryClient();
  const change = useMutation({
    mutationFn: () =>
      apiFetch<void>('/v1/account/password', {
        method: 'POST',
        body: JSON.stringify({ current_password: hasPassword ? current : null, new_password: next }),
      }),
    onSuccess: () => {
      setCurrent('');
      setNext('');
      setRepeat('');
      toast(hasPassword ? a.passwordChanged : a.passwordSet);
      void queryClient.invalidateQueries({ queryKey: ['sessions'] });
      void queryClient.invalidateQueries({ queryKey: ME_KEY });
    },
  });
  // PASSWORD_LOGIN=off: passwords are neither used nor set
  if (meta.data?.password_login === false) return null;
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (next.length < 12) return setLocalError(t.auth.passwordTooShort);
    if (next !== repeat) return setLocalError(t.auth.passwordMismatch);
    setLocalError('');
    change.mutate();
  };
  const error = localError || (change.isError && !needsReauth(change.error) ? errorText(change.error) : '');
  return (
    <details className="card">
      <summary><h2 className="inline">{hasPassword ? a.password : a.setPassword}</h2></summary>
      <form className="form mt-1" onSubmit={submit}>
        {hasPassword && (
          <label className="field">
            <span>{a.currentPassword}</span>
            <input type="password" value={current} onChange={(e) => setCurrent(e.target.value)} required autoComplete="current-password" />
          </label>
        )}
        <label className="field">
          <span>{a.newPassword}</span>
          <input type="password" value={next} onChange={(e) => setNext(e.target.value)} required autoComplete="new-password" />
        </label>
        <label className="field">
          <span>{t.auth.passwordRepeat}</span>
          <input type="password" value={repeat} onChange={(e) => setRepeat(e.target.value)} required autoComplete="new-password" />
        </label>
        {error && <p className="error" role="alert">{error}</p>}
        {needsReauth(change.error) && <ReauthPrompt />}
        <button type="submit" className="button" disabled={change.isPending}>{t.common.save}</button>
      </form>
    </details>
  );
}

/** The link to the OIDC provider: link (with the password), see it, remove it. */
export function SignInSection({ returned = false }: { returned?: boolean }) {
  const t = useT();
  const a = t.account;
  const me = useSession();
  const meta = useMeta();
  const provider = useOidcLabel();
  const { toast, confirm } = useFeedback();
  const queryClient = useQueryClient();
  const [password, setPassword] = useState('');
  // Open when linked: removing the link must not fold the section away. Also open when the person
  // just came back from the provider: the account this device kept may still say "not linked" at
  // that moment, and what they came back for (linked, confirmed, an error) is in here. The account
  // may come from the cache first and learn of the link a moment later: then it opens.
  const [opened, setOpened] = useState(!!me.oidc || returned);
  const [knewLink, setKnewLink] = useState(!!me.oidc);
  if (me.oidc && !knewLink) {
    setKnewLink(true);
    setOpened(true);
  }
  const hasPassword = me.has_password !== false;
  const passwords = meta.data?.password_login !== false;
  const link = useMutation({
    mutationFn: () => startOidc('/v1/auth/oidc/start', { purpose: 'link', password: password || null, return_to: '/profile' }),
  });
  const unlink = useMutation({
    mutationFn: () => apiFetch<void>('/v1/account/oidc', { method: 'DELETE', body: JSON.stringify({ password }) }),
    onSuccess: () => {
      setPassword('');
      toast(a.unlinked);
      void queryClient.invalidateQueries({ queryKey: ME_KEY });
    },
  });
  // Log in with the provider only: needs a fresh login there (the server answers reauth_required)
  const removePassword = useMutation({
    mutationFn: () => apiFetch<void>('/v1/account/password', { method: 'DELETE' }),
    onSuccess: () => {
      toast(a.passwordRemoved(provider));
      void queryClient.invalidateQueries({ queryKey: ME_KEY });
      void queryClient.invalidateQueries({ queryKey: ['sessions'] });
    },
  });
  const askRemovePassword = async () => {
    if (await confirm(a.removePasswordConfirm(provider), { confirmLabel: a.removePassword, danger: true })) {
      removePassword.mutate();
    }
  };
  // Nothing to show without a provider, unless an old link is left
  if (!meta.data?.oidc && !me.oidc) return null;
  const who = me.oidc ? (me.oidc.email ?? me.oidc.preferred_username) : null;
  const canUnlink = !!me.oidc && hasPassword && passwords;
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!me.oidc) return link.mutate();
    if (await confirm(a.unlinkConfirm(provider), { confirmLabel: a.unlink, danger: true })) unlink.mutate();
  };
  const error = link.error ?? unlink.error ?? (needsReauth(removePassword.error) ? null : removePassword.error);
  const busy = link.isPending || link.isSuccess || unlink.isPending;
  return (
    <details className="card" open={opened || undefined} onToggle={(event) => setOpened(event.currentTarget.open)}>
      <summary><h2 className="inline">{a.signIn}</h2></summary>
      <form className="form mt-1" onSubmit={submit}>
        <p className="m-0">{me.oidc ? a.linkedAs(provider, who) : a.notLinked(provider)}</p>
        {!hasPassword && <p className="subtle small m-0">{a.onlyProvider(provider)}</p>}
        {(canUnlink || (!me.oidc && hasPassword)) && (
          <label className="field">
            <span>{me.oidc ? a.confirmPassword : a.linkPassword}</span>
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required autoComplete="current-password" />
          </label>
        )}
        {error && <p className="error" role="alert">{errorText(error)}</p>}
        {!me.oidc && (
          <button type="submit" className="button" disabled={busy || (hasPassword && !password)}>
            {busy ? t.oidc.redirecting(provider) : t.oidc.link(provider)}
          </button>
        )}
        {canUnlink && (
          <button type="submit" className="button" disabled={busy || !password}>{a.unlink}</button>
        )}
        {canUnlink && (
          <div className="form mt-1">
            <p className="subtle small m-0">{a.removePasswordHint(provider)}</p>
            {needsReauth(removePassword.error) && <ReauthPrompt />}
            <button type="button" className="button" onClick={askRemovePassword} disabled={removePassword.isPending}>
              {a.removePassword}
            </button>
          </div>
        )}
      </form>
    </details>
  );
}

export function Devices() {
  const t = useT();
  const a = t.account;
  const f = useFormat();
  const provider = useOidcLabel();
  const { toast } = useFeedback();
  const queryClient = useQueryClient();
  const sessions = useQuery({
    queryKey: ['sessions'],
    queryFn: () => apiFetch<DeviceSession[]>('/v1/account/sessions'),
  });
  const refresh = () => queryClient.invalidateQueries({ queryKey: ['sessions'] });
  const revoke = useMutation({
    mutationFn: (id: number) => apiFetch<void>(`/v1/account/sessions/${id}`, { method: 'DELETE' }),
    onSuccess: refresh,
  });
  const revokeOthers = useMutation({
    mutationFn: () => apiFetch<void>('/v1/account/sessions/revoke-others', { method: 'POST' }),
    onSuccess: () => {
      toast(a.signedOutOthers);
      void refresh();
    },
  });
  const state = queryState([sessions], !!sessions.data);
  const others = sessions.data?.filter((s) => !s.current).length ?? 0;
  return (
    <section className="card">
      <h2 className="mt-0">{a.devices}</h2>
      {state ?? (
        <ul className="list">
          {sessions.data!.map((s) => (
            <li key={s.id} className="row wrap">
              <span className="main">
                <span className="title">{s.device ?? a.unknownDevice}</span>
                <div className="meta">
                  {[
                    s.current && a.thisDevice,
                    s.auth_method === 'oidc' && a.viaProvider(provider),
                    a.lastSeen(f.date(s.last_seen_at ?? s.created_at)),
                  ].filter(Boolean).join(' · ')}
                </div>
              </span>
              {!s.current && (
                <button type="button" className="button small" onClick={() => revoke.mutate(s.id)} disabled={revoke.isPending}>
                  {a.signOutDevice}
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {others > 1 && (
        <button type="button" className="button" onClick={() => revokeOthers.mutate()} disabled={revokeOthers.isPending}>
          {a.signOutOthers}
        </button>
      )}
      {(revoke.isError || revokeOthers.isError) && (
        <p className="error" role="alert">{errorText(revoke.error ?? revokeOthers.error)}</p>
      )}
    </section>
  );
}

/** Keys for other apps (a start page, a shortcut): read the training days, nothing else. */
export function ApiKeys() {
  const t = useT();
  const k = t.apiKeys;
  const f = useFormat();
  const { confirm } = useFeedback();
  const queryClient = useQueryClient();
  const keys = useQuery({ queryKey: API_KEYS_KEY, queryFn: () => apiFetch<ApiKey[]>('/v1/account/tokens') });
  const [label, setLabel] = useState('');
  const [expiry, setExpiry] = useState('');
  const [created, setCreated] = useState<ApiKeyCreated | null>(null);
  const [copied, setCopied] = useState(false);
  const create = useMutation({
    mutationFn: () =>
      apiFetch<ApiKeyCreated>('/v1/account/tokens', {
        method: 'POST',
        body: JSON.stringify({ label: label.trim(), scopes: ['read'], expires_in_days: expiry ? Number(expiry) : null }),
      }),
    onSuccess: (key) => {
      setCreated(key);
      setCopied(false);
      setLabel('');
      void queryClient.invalidateQueries({ queryKey: API_KEYS_KEY });
    },
  });
  const revoke = useMutation({
    mutationFn: (id: number) => apiFetch<void>(`/v1/account/tokens/${id}`, { method: 'DELETE' }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: API_KEYS_KEY }),
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (label.trim()) create.mutate();
  };
  const copy = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
    } catch {
      // Not allowed: the field stays selectable
    }
  };
  const ask = async (key: ApiKey) => {
    if (await confirm(k.revokeConfirm(key.label), { confirmLabel: k.revoke, danger: true })) revoke.mutate(key.id);
  };
  const active = keys.data?.filter((key) => !key.revoked_at) ?? [];

  return (
    <section className="card" aria-labelledby="api-keys">
      <h2 id="api-keys" className="mt-0">{k.title}</h2>
      <p className="subtle">{k.intro}</p>
      {created && (
        <div className="notice key-box" role="status">
          <p className="m-0"><strong>{k.createdTitle(created.label)}</strong> {k.onlyNow}</p>
          <input readOnly value={created.token} onFocus={(e) => e.target.select()} aria-label={k.theKey} spellCheck={false} />
          <div className="button-row mt-0">
            <button type="button" className="button primary" onClick={() => void copy(created.token)}>{copied ? k.copied : k.copy}</button>
            <button type="button" className="button" onClick={() => setCreated(null)}>{t.common.close}</button>
          </div>
        </div>
      )}
      {queryState([keys], !!keys.data) ?? (active.length > 0 && (
        <ul className="list">
          {active.map((key) => (
            <li key={key.id} className="row wrap">
              <span className="main">
                <span className="title">{key.label}</span>
                <span className="meta">
                  {[
                    key.scopes.map((scope) => k.scopes[scope] ?? scope).join(', '),
                    key.last_used_at ? k.lastUsed(f.date(key.last_used_at)) : k.neverUsed,
                    key.expires_at && k.expires(f.date(key.expires_at)),
                  ].filter(Boolean).join(' · ')}
                </span>
              </span>
              <button type="button" className="button small" onClick={() => void ask(key)} disabled={revoke.isPending}>{k.revoke}</button>
            </li>
          ))}
        </ul>
      ))}
      <details>
        <summary className="link-button">{k.add}</summary>
        <form className="form" onSubmit={submit}>
          <label className="field">
            <span>{k.label}</span>
            <input value={label} onChange={(e) => setLabel(e.target.value)} maxLength={80} required placeholder={k.labelHint} />
          </label>
          <p className="subtle small m-0">{k.mayRead}</p>
          <label className="field">
            <span>{k.validity}</span>
            <select value={expiry} onChange={(e) => setExpiry(e.target.value)}>
              <option value="">{k.untilRevoked}</option>
              {[30, 90, 365].map((days) => <option key={days} value={days}>{k.days(days)}</option>)}
            </select>
          </label>
          <div className="button-row mt-0">
            <button type="submit" className="button" disabled={create.isPending || !label.trim()}>{k.create}</button>
          </div>
        </form>
      </details>
      {(create.isError || revoke.isError) && <p className="error" role="alert">{errorText(create.error ?? revoke.error)}</p>}
    </section>
  );
}

export function MyData() {
  const a = useT().account;
  return (
    <section>
      <h2>{a.myData}</h2>
      <p className="subtle small">{a.myDataHint}</p>
      <p><a className="button" href={apiUrl('/v1/account/export.json')} download>{a.download}</a></p>
    </section>
  );
}

export function DeleteAccount() {
  const t = useT();
  const a = t.account;
  const { confirm } = useFeedback();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const me = useSession();
  const hasPassword = me.has_password !== false;
  const [password, setPassword] = useState('');
  const remove = useMutation({
    mutationFn: () =>
      apiFetch<void>('/v1/account', { method: 'DELETE', body: JSON.stringify({ password: hasPassword ? password : null }) }),
    onSuccess: () => {
      window.dispatchEvent(new Event('app:logout'));
      queryClient.clear();
      queryClient.setQueryData(ME_KEY, null);
      navigate('/', { replace: true });
    },
  });
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (await confirm(a.deleteConfirm, { confirmLabel: a.deleteSubmit, danger: true })) remove.mutate();
  };
  return (
    <details className="card danger-zone">
      <summary><h2 className="inline">{a.deleteTitle}</h2></summary>
      <form className="form mt-1" onSubmit={submit}>
        <p className="m-0">{a.deleteIntro}</p>
        {hasPassword && (
          <label className="field">
            <span>{a.deleteConfirmPassword}</span>
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required autoComplete="current-password" />
          </label>
        )}
        {remove.isError && !needsReauth(remove.error) && <p className="error" role="alert">{errorText(remove.error)}</p>}
        {needsReauth(remove.error) && <ReauthPrompt />}
        <button type="submit" className="button primary danger" disabled={remove.isPending || (hasPassword && !password)}>{a.deleteSubmit}</button>
      </form>
    </details>
  );
}

/** The confirmed address (for "forgot password"), one waiting for confirmation, and changing it. */
export function EmailAddress() {
  const t = useT();
  const a = t.account;
  const me = useSession();
  const meta = useMeta();
  const { toast } = useFeedback();
  const queryClient = useQueryClient();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const hasPassword = me.has_password !== false;
  const confirmation = hasPassword ? password : null;
  const refresh = () => queryClient.invalidateQueries({ queryKey: ME_KEY });
  const change = useMutation({
    mutationFn: () =>
      apiFetch<void>('/v1/account/email', { method: 'POST', body: JSON.stringify({ email: email.trim(), password: confirmation }) }),
    onSuccess: () => {
      setEmail('');
      setPassword('');
      toast(a.emailSent);
      void refresh();
    },
  });
  const cancel = useMutation({
    mutationFn: () => apiFetch<void>('/v1/account/email/pending', { method: 'DELETE' }),
    onSuccess: refresh,
  });
  const remove = useMutation({
    mutationFn: () => apiFetch<void>('/v1/account/email', { method: 'DELETE', body: JSON.stringify({ password: confirmation }) }),
    onSuccess: () => {
      setPassword('');
      toast(a.emailRemoved);
      void refresh();
    },
  });
  // Without e-mail on the instance an address is useless; an old one can still be removed
  if (!meta.data?.mail && !me.email) return null;
  const submit = (event: FormEvent) => {
    event.preventDefault();
    change.mutate();
  };
  const error = change.error ?? cancel.error ?? remove.error;
  return (
    <details className="card" open={!!me.email_pending || undefined}>
      <summary><h2 className="inline">{a.email}</h2></summary>
      <div className="form mt-1">
        <p className="subtle small m-0">{a.emailHint}</p>
        <p className="m-0">{me.email ? a.emailCurrent(me.email) : a.emailNone}</p>
        {me.email_pending && (
          <div className="button-row mt-0">
            <p className="m-0" role="status">{a.emailPending(me.email_pending)}</p>
            <button type="button" className="button small" onClick={() => cancel.mutate()} disabled={cancel.isPending}>
              {a.emailCancel}
            </button>
          </div>
        )}
        <form className="form" onSubmit={submit}>
          {meta.data?.mail && (
            <label className="field">
              <span>{a.emailNew}</span>
              <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} maxLength={254} autoComplete="email" />
            </label>
          )}
          {hasPassword && (
            <label className="field">
              <span>{a.confirmPassword}</span>
              <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required autoComplete="current-password" />
            </label>
          )}
          {error && !needsReauth(error) && <p className="error" role="alert">{errorText(error)}</p>}
          {needsReauth(error) && <ReauthPrompt />}
          <div className="button-row mt-0">
            {meta.data?.mail && (
              <button type="submit" className="button primary" disabled={change.isPending || !email.trim()}>{a.emailSend}</button>
            )}
            {me.email && (
              <button type="button" className="button" onClick={() => remove.mutate()} disabled={remove.isPending || (hasPassword && !password)}>
                {a.emailRemove}
              </button>
            )}
          </div>
        </form>
      </div>
    </details>
  );
}
