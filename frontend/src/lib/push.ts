/**
 * Web Push in the browser: can this device get notifications, and turning them on or off.
 * They need a service worker, the Push API and permission. On iPhone and iPad (iOS 16.4+) that
 * exists only in the web app added to the home screen.
 */
import { ApiError, apiFetch } from './api';
import type { PushDevice } from './types';

export type PushSupport = 'supported' | 'unsupported' | 'ios-needs-install';
/** Why nothing can be chosen here, or that it can */
export type PushState = 'unsupported' | 'ios-needs-install' | 'denied' | 'ready';
/** Which of the two a device gets */
export type PushChoice = Pick<PushDevice, 'morning' | 'evening'>;

/** The parts of the browser this module looks at; tests pass their own */
export interface PushEnvironment {
  userAgent: string;
  platform: string;
  maxTouchPoints: number;
  /** navigator.standalone (iOS) or display-mode: standalone */
  standalone: boolean;
  hasServiceWorker: boolean;
  hasPushManager: boolean;
  hasNotification: boolean;
}

export function browserEnvironment(): PushEnvironment {
  const nav = navigator as Navigator & { standalone?: boolean };
  return {
    userAgent: nav.userAgent,
    platform: nav.platform ?? '',
    maxTouchPoints: nav.maxTouchPoints ?? 0,
    standalone: nav.standalone === true || window.matchMedia?.('(display-mode: standalone)').matches === true,
    hasServiceWorker: 'serviceWorker' in nav,
    hasPushManager: 'PushManager' in window,
    hasNotification: 'Notification' in window,
  };
}

export function isIos(env: PushEnvironment): boolean {
  // iPadOS reports itself as a Mac; touch gives it away
  return /iPad|iPhone|iPod/.test(env.userAgent) || (env.platform === 'MacIntel' && env.maxTouchPoints > 1);
}

export function pushSupport(env: PushEnvironment): PushSupport {
  if (isIos(env) && !env.standalone) return 'ios-needs-install';
  return env.hasServiceWorker && env.hasPushManager && env.hasNotification ? 'supported' : 'unsupported';
}

export function pushState(support: PushSupport, permission: NotificationPermission | null): PushState {
  if (support !== 'supported') return support;
  return permission === 'denied' ? 'denied' : 'ready';
}

/** Asked for anew each time: the person can change it in the browser while the page is open. */
export function currentPushState(): PushState {
  return pushState(pushSupport(browserEnvironment()), typeof Notification === 'undefined' ? null : Notification.permission);
}

export function keyBytes(base64url: string): Uint8Array<ArrayBuffer> {
  const base64 = base64url.replace(/-/g, '+').replace(/_/g, '/');
  const binary = atob(base64 + '='.repeat((4 - (base64.length % 4)) % 4));
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  return bytes;
}

function sameKey(subscription: PushSubscription, key: Uint8Array): boolean {
  const current = subscription.options?.applicationServerKey;
  if (!current) return true;
  const bytes = new Uint8Array(current);
  return bytes.length === key.length && bytes.every((value, index) => value === key[index]);
}

/** This browser's subscription, if any. Never waits for a service worker that is not there. */
export async function localSubscription(): Promise<PushSubscription | null> {
  const registration = await navigator.serviceWorker?.getRegistration();
  return (await registration?.pushManager.getSubscription()) ?? null;
}

function register(subscription: PushSubscription, more: PushChoice | { refresh: true }): Promise<PushDevice> {
  return apiFetch<PushDevice>('/v1/push/subscriptions', {
    method: 'POST',
    body: JSON.stringify({ ...subscription.toJSON(), ...more }),
  });
}

/**
 * What this device gets; null: nothing. Tells the server at the same time that the device is still there
 * (after a new login it is the same one), but never turns anything on that was ended from elsewhere.
 */
export async function thisDevice(): Promise<PushDevice | null> {
  if (currentPushState() !== 'ready' || Notification.permission !== 'granted') return null;
  const subscription = await localSubscription();
  if (!subscription) return null;
  try {
    return await register(subscription, { refresh: true });
  } catch (error) {
    if (error instanceof ApiError && error.code === 'push_not_found') return null;
    throw error;
  }
}

export class PermissionDeniedError extends Error {}

/** Ask for permission (call from a tap), subscribe and register this device with the server. */
export async function enablePush(publicKey: string, choice: PushChoice): Promise<PushDevice> {
  const permission = await Notification.requestPermission();
  if (permission !== 'granted') throw new PermissionDeniedError(permission);
  const registration = await navigator.serviceWorker.ready;
  const key = keyBytes(publicKey);
  let subscription = await registration.pushManager.getSubscription();
  if (subscription && !sameKey(subscription, key)) {
    // The server has a new key (e.g. restored from another backup): subscribe again
    await subscription.unsubscribe();
    subscription = null;
  }
  subscription ??= await registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: key });
  return register(subscription, choice);
}

/** After a logout, or when the last one is turned off: nothing can arrive here any more (best effort). */
export async function forgetLocalSubscription(): Promise<void> {
  try {
    await (await localSubscription())?.unsubscribe();
  } catch {
    // The server has already removed it
  }
}
