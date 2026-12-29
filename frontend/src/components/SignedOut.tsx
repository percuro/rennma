import { lazy, Suspense, useEffect, useRef } from 'react';
import { useLocation } from 'react-router-dom';
import { useMutation } from '@tanstack/react-query';
import { loadChunk } from '../app/lazy';
import { useMeta } from '../hooks/useMeta';
import { useOidcLabel } from '../hooks/useOidcLabel';
import { useSetupStatus } from '../hooks/useSetupStatus';
import { useT } from '../i18n';
import { errorText } from '../lib/api';
import { CONNECT_PATH, connectRequest } from '../lib/connect';
import { loginReturnPath, startOidc } from '../lib/oidc';
import { LoginPage } from '../pages/LoginPage';
import { Loading } from './Status';

// Shown once in the life of an instance, before its first account…
const SetupPage = lazy(() => loadChunk(() => import('../pages/SetupPage')).then((m) => ({ default: m.SetupPage })));
// …and once per person, when the overview invited them
const JoinConnectPage = lazy(() => loadChunk(() => import('../pages/JoinConnectPage')).then((m) => ({ default: m.JoinConnectPage })));

/** Login, or the first-run setup while the instance has no account yet. */
export function SignedOut({ via }: { via: boolean }) {
  const setup = useSetupStatus();
  const { pathname } = useLocation();
  if (setup.isPending) return <main className="center"><Loading /></main>;
  const joining = pathname === CONNECT_PATH && !!connectRequest()?.invite;
  if (setup.data?.needed || joining) {
    return (
      <Suspense fallback={<main className="center"><Loading /></main>}>
        {setup.data?.needed ? <SetupPage /> : <JoinConnectPage />}
      </Suspense>
    );
  }
  return <SignIn via={via} />;
}

/** `via`: opened from another app, which means through the provider. `notice`: why it is asked for again. */
export function SignIn({ via, notice }: { via: boolean; notice?: string }) {
  return via ? <PassThrough notice={notice} /> : <LoginPage notice={notice} />;
}

/**
 * Opened from another app with ?via=provider and no session: the login at the provider starts at
 * once and comes back to this page. Without a provider, or when it cannot start, the login page
 * shows why; a failed login comes back to /login#error=…, without the parameter, so never twice.
 */
function PassThrough({ notice }: { notice?: string }) {
  const t = useT();
  const meta = useMeta();
  const provider = useOidcLabel();
  const { pathname } = useLocation();
  const oidc = !!meta.data?.oidc;
  const { mutate, isError, error } = useMutation({
    mutationFn: (returnTo: string) => startOidc('/v1/auth/oidc/start', { purpose: 'login', return_to: returnTo }),
  });
  const started = useRef(false);
  useEffect(() => {
    if (!oidc || started.current) return;
    started.current = true;
    mutate(loginReturnPath(pathname));
  }, [oidc, mutate, pathname]);

  if (meta.isPending) return <main className="center"><Loading /></main>;
  if (!oidc || isError) return <LoginPage notice={notice} error={isError ? errorText(error) : undefined} />;
  return <main className="center"><p role="status">{t.oidc.redirecting(provider)}</p></main>;
}
