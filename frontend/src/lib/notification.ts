/** What the service worker shows. Kept free of its globals, so Vitest can test it. */
import { APP_NAME } from '../app/brand';

export interface PushPayload {
  title: string;
  body: string;
  tag: string;
  url: string;
}

const text = (value: unknown): value is string => typeof value === 'string' && value !== '';

/** Never throws: a push that cannot be read still has to show something (Safari requires it). */
export function parsePayload(raw: string | null | undefined): PushPayload {
  let data: Partial<Record<keyof PushPayload, unknown>> = {};
  try {
    data = Object(JSON.parse(raw || 'null')) as typeof data;
  } catch {
    // Shown with the name of the app alone
  }
  const { title, body, tag, url } = data;
  return {
    title: text(title) ? title : APP_NAME,
    body: text(body) ? body : '',
    tag: text(tag) ? tag : 'balance',
    // Only paths inside the app: a payload never sends anybody elsewhere
    url: text(url) && /^\/(?![/\\])/.test(url) ? url : '/',
  };
}

export function notificationOptions(payload: PushPayload): NotificationOptions {
  return { body: payload.body, tag: payload.tag, icon: '/icon-192.png', badge: '/badge-96.png', data: payload };
}
