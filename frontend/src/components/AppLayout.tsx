import { lazy, Suspense, useEffect, useRef, useState, type ReactNode } from 'react';
import { NavLink, Outlet, useLocation, useNavigationType } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import type { Me } from '../lib/types';
import { ME_KEY, useMe } from '../hooks/useMe';
import { SessionContext } from '../hooks/useSession';
import { useMeta } from '../hooks/useMeta';
import { useViaProvider } from '../hooks/useViaProvider';
import { openedFromHome } from '../lib/entry';
import { loadChunk } from '../app/lazy';
import { APP_NAME } from '../app/brand';
import { useT } from '../i18n';
import { Loading } from './Status';
import { OfflineBanner } from './OfflineBanner';
import { CalendarIcon, ChartIcon, ChevronLeftIcon, HeartIcon, SunIcon, UserIcon } from './Icons';
import { BrandMark } from './BrandMark';
import { GARMIN_KEY, useFreshTraining } from '../hooks/useGarmin';
import { TRAINING_KEY } from '../hooks/useTraining';

// Whoever is signed in needs none of it at the start: its own chunk
const SignedOut = lazy(() => loadChunk(() => import('./SignedOut')).then((m) => ({ default: m.SignedOut })));
const SignIn = lazy(() => loadChunk(() => import('./SignedOut')).then((m) => ({ default: m.SignIn })));

export function AppLayout() {
  const me = useMe();
  const t = useT();
  const queryClient = useQueryClient();
  // The last signed-in state: if the session expires, the page stays (with its input) behind the login dialog
  const [lastMe, setLastMe] = useState<Me | null>(null);
  if (me.data && me.data !== lastMe) setLastMe(me.data);
  const [via, viaDone] = useViaProvider();
  // Signed in for real (not only the account this device kept): nothing left to pass through
  if (via && me.data && me.isFetchedAfterMount) viaDone();

  useEffect(() => {
    const onUnauthorized = () => queryClient.setQueryData(ME_KEY, null);
    // Logged out or account deleted: nothing of this person stays on the device
    const onLogout = () => {
      setLastMe(null);
      queryClient.removeQueries({ queryKey: TRAINING_KEY });
      queryClient.removeQueries({ queryKey: GARMIN_KEY });
    };
    window.addEventListener('app:unauthorized', onUnauthorized);
    window.addEventListener('app:logout', onLogout);
    return () => {
      window.removeEventListener('app:unauthorized', onUnauthorized);
      window.removeEventListener('app:logout', onLogout);
    };
  }, [queryClient]);

  if (me.isPending) return <main className="center"><Loading /></main>;
  if (me.data) return <SignedIn me={me.data} />;
  if (me.isError) {
    return (
      <main className="center">
        <p role="alert">{t.app.serverUnreachable}</p>
        <button type="button" className="button" onClick={() => me.refetch()}>{t.common.retry}</button>
      </main>
    );
  }
  if (lastMe) {
    return (
      <>
        <SignedIn me={lastMe} />
        <LoginOverlay>
          <Suspense fallback={<Loading />}>
            <SignIn via={via} notice={t.app.sessionExpired} />
          </Suspense>
        </LoginOverlay>
      </>
    );
  }
  return <Suspense fallback={<main className="center"><Loading /></main>}><SignedOut via={via} /></Suspense>;
}

/**
 * On top of everything, an open sheet included (hence a modal dialog, and none that Escape closes):
 * what was typed there is still there after the login.
 */
function LoginOverlay({ children }: { children: ReactNode }) {
  const t = useT();
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (!ref.current?.open) ref.current?.showModal();
  }, []);
  return (
    <dialog
      ref={ref}
      className="overlay"
      aria-label={t.app.sessionExpired}
      onCancel={(event) => event.preventDefault()}
      // Chrome closes it on the second Escape no matter what
      onClose={(event) => event.currentTarget.showModal()}
    >
      {children}
    </dialog>
  );
}

// Made of panes: these pages take the room of a wide window
const BROAD = ['/', '/plan', '/plan/review', '/history', '/recovery', '/recovery/dna'];
// Two columns of rows
const WIDE = ['/profile', '/admin'];

const roomFor = (pathname: string) => (BROAD.includes(pathname) ? 'content broad' : WIDE.includes(pathname) ? 'content wide' : 'content');

function SignedIn({ me }: { me: Me }) {
  const t = useT();
  const { pathname } = useLocation();
  usePageChange();
  useFreshTraining();

  return (
    <SessionContext.Provider value={me}>
      <a className="skip-link" href="#content">{t.nav.skip}</a>
      <header className="topbar">
        <HomeLink />
        <NavLink to="/" className="brand" viewTransition><BrandMark />{APP_NAME}</NavLink>
        <Places />
        <span className="spacer" />
        <NavLink to="/profile" className="icon-button" viewTransition aria-label={t.nav.profile}>
          <UserIcon />
        </NavLink>
      </header>
      <UpdateBanner />
      <OfflineBanner />
      {/* Screen readers hear the name of the page after a change of page */}
      <p id={ANNOUNCER_ID} className="sr-only" role="status" />
      <main id="content" className={roomFor(pathname)} tabIndex={-1}>
        <Outlet />
      </main>
    </SessionContext.Provider>
  );
}

/**
 * The places of the training log: today, the plan, everything done before, and
 * how the person is.
 * At the bottom on a phone (where the thumb is), in the top bar in a wide window.
 */
function Places() {
  const t = useT();
  return (
    <nav className="appnav" aria-label={t.nav.pages}>
      <Place to="/" icon={<SunIcon />}>{t.nav.today}</Place>
      <Place to="/plan" icon={<CalendarIcon />}>{t.nav.plan}</Place>
      <Place to="/history" icon={<ChartIcon />}>{t.nav.history}</Place>
      <Place to="/recovery" icon={<HeartIcon />}>{t.nav.recovery}</Place>
    </nav>
  );
}

function Place({ to, icon, children }: { to: string; icon: ReactNode; children: ReactNode }) {
  return (
    <NavLink to={to} end={to === '/'} viewTransition>
      <span className="nav-icon">{icon}</span>
      <span className="nav-label">{children}</span>
    </NavLink>
  );
}

/**
 * The window title follows the heading of the page ("Today · <name>"): an installed
 * app shows it in its window and in the task switcher, a browser in its tab.
 *
 * After a change of page (not on the first load, not after a redirect) the focus moves to the
 * start of the content, as after a page load, and the new heading is announced once it shows.
 */
const ANNOUNCER_ID = 'page-announcer';

function announce(text: string) {
  const region = document.getElementById(ANNOUNCER_ID);
  if (region) region.textContent = text;
}

function usePageChange() {
  const { pathname } = useLocation();
  const navigationType = useNavigationType();
  const firstPath = useRef(true);
  const announcePending = useRef(false);

  useEffect(() => {
    if (firstPath.current) {
      firstPath.current = false;
      return;
    }
    if (navigationType === 'REPLACE') return;
    const main = document.getElementById('content');
    main?.focus({ preventScroll: true });
    // A page that still loads its data gets its heading later; the observer below announces it then
    const h1 = main?.querySelector('h1');
    const heading = (h1?.dataset.title ?? h1?.textContent)?.trim();
    announcePending.current = !heading;
    announce(heading ?? '');
  }, [pathname, navigationType]);

  useEffect(() => {
    const main = document.getElementById('content');
    if (!main) return;
    const update = () => {
      // data-title: a shorter name than the heading itself (the date on Today)
      const h1 = main.querySelector('h1');
      const heading = (h1?.dataset.title ?? h1?.textContent)?.trim();
      const title = heading ? `${heading} · ${APP_NAME}` : APP_NAME;
      if (document.title !== title) document.title = title;
      if (heading && announcePending.current) {
        announcePending.current = false;
        announce(heading);
      }
    };
    update();
    const observer = new MutationObserver(update);
    observer.observe(main, { childList: true, subtree: true, characterData: true });
    return () => {
      observer.disconnect();
      document.title = APP_NAME;
    };
  }, []);
}

/**
 * The way back to the household's overview: only in a tab opened from there (lib/entry.ts), and
 * only to the address the operator configured (VORZIMMA_URL), never one from the request.
 */
function HomeLink() {
  const t = useT();
  const url = useMeta().data?.vorzimma_url;
  if (!url || !openedFromHome()) return null;
  return (
    <a className="home-link" href={url} aria-label={t.nav.backHome('vorzimma')}>
      <ChevronLeftIcon />
      vorzimma
    </a>
  );
}

/** Offers a reload when the service worker has a new version (see main.tsx). */
function UpdateBanner() {
  const t = useT();
  const [available, setAvailable] = useState(false);
  useEffect(() => {
    const show = () => setAvailable(true);
    window.addEventListener('app:update-available', show);
    return () => window.removeEventListener('app:update-available', show);
  }, []);
  if (!available) return null;
  return (
    <div className="banner" role="status">
      <span>{t.app.updateAvailable}</span>
      <button type="button" className="button small primary" onClick={() => window.dispatchEvent(new Event('app:apply-update'))}>
        {t.app.reload}
      </button>
    </div>
  );
}
