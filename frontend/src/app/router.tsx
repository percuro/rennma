import { createBrowserRouter, Navigate } from 'react-router-dom';
import { AppLayout } from '../components/AppLayout';
import { Loading, PageFailed } from '../components/Status';
import { TodayPage } from '../pages/TodayPage';
import { lazyPage } from './lazy';
import { takeConnectRequest } from '../lib/connect';
import { takeEntryMarks } from '../lib/entry';

// Today is what people open, so it is in the main chunk. Every other page is its own chunk,
// loaded on first use; the service worker precaches all of them.
const page = {
  invite: lazyPage(() => import('../pages/InvitePage'), (m) => m.InvitePage),
  register: lazyPage(() => import('../pages/RegisterPage'), (m) => m.RegisterPage),
  forgotPassword: lazyPage(() => import('../pages/ForgotPasswordPage'), (m) => m.ForgotPasswordPage),
  plan: lazyPage(() => import('../pages/PlanPage'), (m) => m.PlanPage),
  planSetup: lazyPage(() => import('../pages/PlanSetupPage'), (m) => m.PlanSetupPage),
  dna: lazyPage(() => import('../pages/DnaPage'), (m) => m.DnaPage),
  review: lazyPage(() => import('../pages/ReviewPage'), (m) => m.ReviewPage),
  plannedSession: lazyPage(() => import('../pages/PlannedSessionPage'), (m) => m.PlannedSessionPage),
  recovery: lazyPage(() => import('../pages/RecoveryPage'), (m) => m.RecoveryPage),
  history: lazyPage(() => import('../pages/HistoryPage'), (m) => m.HistoryPage),
  galaxy: lazyPage(() => import('../pages/GalaxyPage'), (m) => m.GalaxyPage),
  activity: lazyPage(() => import('../pages/ActivityPage'), (m) => m.ActivityPage),
  profile: lazyPage(() => import('../pages/ProfilePage'), (m) => m.ProfilePage),
  admin: lazyPage(() => import('../pages/AdminPage'), (m) => m.AdminPage),
  connect: lazyPage(() => import('../pages/ConnectPage'), (m) => m.ConnectPage),
};

// Pages without the app's frame: one-time links (token in the fragment) and registration
const standalone = { HydrateFallback: Loading, errorElement: <PageFailed /> };

// Before the router reads the address
takeEntryMarks();
// …and what the overview asks for when it wants to be connected (lib/connect.ts)
takeConnectRequest();

export const router = createBrowserRouter([
  { path: '/invite', lazy: page.invite, ...standalone },
  { path: '/register', lazy: page.register, ...standalone },
  { path: '/forgot-password', lazy: page.forgotPassword, ...standalone },
  {
    path: '/',
    element: <AppLayout />,
    HydrateFallback: Loading,
    children: [
      {
        // A page that fails to load shows inside the frame, with the navigation still there
        errorElement: <PageFailed />,
        children: [
          { index: true, element: <TodayPage /> },
          { path: 'today', element: <Navigate to="/" replace /> },
          { path: 'plan', lazy: page.plan },
          // One route: what is typed in stays from step to step
          { path: 'plan/setup/:step?', lazy: page.planSetup },
          { path: 'recovery/dna', lazy: page.dna },
          { path: 'plan/review', lazy: page.review },
          { path: 'plan/sessions/:id', lazy: page.plannedSession },
          { path: 'recovery', lazy: page.recovery },
          { path: 'history', lazy: page.history },
          { path: 'history/galaxy', lazy: page.galaxy },
          { path: 'activities/:id', lazy: page.activity },
          { path: 'profile', lazy: page.profile },
          { path: 'admin', lazy: page.admin },
          { path: 'connect', lazy: page.connect },
          { path: '*', element: <Navigate to="/" replace /> },
        ],
      },
    ],
  },
]);
