/// <reference lib="webworker" />
/**
 * Service worker: keeps the app shell, and shows the notifications of the balance.
 * API responses never come from this cache.
 */
import { cleanupOutdatedCaches, createHandlerBoundToURL, precacheAndRoute } from 'workbox-precaching';
import { NavigationRoute, registerRoute } from 'workbox-routing';
import { notificationOptions, parsePayload, type PushPayload } from './lib/notification';

declare let self: ServiceWorkerGlobalScope;

// A new version waits until the person reloads (src/main.tsx offers it), so nothing switches mid-entry
self.addEventListener('message', (event) => {
  if ((event.data as { type?: string } | null)?.type === 'SKIP_WAITING') void self.skipWaiting();
});

// Icons are requested with ?v=… (see vite.config.ts); the cached file answers those too
precacheAndRoute(self.__WB_MANIFEST, { ignoreURLParametersMatching: [/^utm_/, /^fbclid$/, /^v$/] });
cleanupOutdatedCaches();
registerRoute(new NavigationRoute(createHandlerBoundToURL('/index.html'), { denylist: [/^\/api\//] }));

self.addEventListener('push', (event) => {
  const payload = parsePayload(event.data?.text());
  event.waitUntil(self.registration.showNotification(payload.title, notificationOptions(payload)));
});

/** Bring an open window to the front and to that page, or open one. */
async function openApp(path: string): Promise<void> {
  const windows = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
  const [open] = windows;
  if (!open) return void (await self.clients.openWindow(path));
  const window = await open.focus();
  // Already there: the page fetches anew by itself, and what is being entered stays
  if (new URL(window.url).pathname === path) return;
  try {
    await window.navigate(path);
  } catch {
    // Not in the hands of this service worker yet (the very first visit)
    await self.clients.openWindow(path);
  }
}

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  event.waitUntil(openApp((event.notification.data as PushPayload | undefined)?.url ?? '/'));
});

interface SubscriptionChangeEvent extends ExtendableEvent {
  readonly oldSubscription: PushSubscription | null;
  readonly newSubscription: PushSubscription | null;
}

async function renewed(change: SubscriptionChangeEvent): Promise<void> {
  let subscription = change.newSubscription;
  if (!subscription) {
    const config = await fetch('/api/v1/push/config', { credentials: 'same-origin' });
    if (!config.ok) return;
    const { public_key: key } = (await config.json()) as { public_key: string | null };
    if (!key) return;
    subscription = await self.registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: key });
  }
  await fetch('/api/v1/push/subscriptions', {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', 'X-App-CSRF': '1' },
    body: JSON.stringify({ ...subscription.toJSON(), old_endpoint: change.oldSubscription?.endpoint, refresh: true }),
  });
}

// The browser renewed the subscription (Firefox does this now and then): tell the server
self.addEventListener('pushsubscriptionchange', (event) => {
  const change = event as SubscriptionChangeEvent;
  change.waitUntil(renewed(change));
});
