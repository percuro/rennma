import { useI18n } from './context';

// Only the profile speaks of keys: these words come with it, not with the app's start
const de = {
  title: 'Schlüssel für andere Apps',
  sheetTitle: 'Was andere Apps lesen dürfen',
  count: (n: number) => (n === 0 ? 'Keiner' : n === 1 ? 'Einer aktiv' : `${n} aktiv`),
  intro: 'Mit einem Schlüssel kann eine andere App lesen, was geplant ist und was du trainiert hast, zum Beispiel eine Startseite wie vorzimma oder ein Kurzbefehl am iPhone. Mehr kann sie damit nicht: kein Zugang, nichts ändern, kein Garmin-Schlüssel.',
  add: 'Neuen Schlüssel erstellen',
  label: 'Wofür?',
  labelHint: 'z. B. Startseite',
  mayRead: 'Darf lesen: geplante Einheiten, alle Aktivitäten mit Dauer, Distanz, Intensität und Belastung, dein Saisonziel und die Bereitschaft des Tages.',
  validity: 'Gültig',
  untilRevoked: 'bis zum Widerrufen',
  days: (n: number) => `${n} Tage`,
  create: 'Schlüssel erstellen',
  createdTitle: (label: string) => `Schlüssel für „${label}“.`,
  onlyNow: 'Er wird nur jetzt angezeigt: Kopiere ihn in die andere App.',
  theKey: 'Der neue Schlüssel',
  lastUsed: (date: string) => `zuletzt benutzt am ${date}`,
  neverUsed: 'noch nie benutzt',
  expires: (date: string) => `gültig bis ${date}`,
  revoke: 'Widerrufen',
  revokeConfirm: (label: string) => `Schlüssel „${label}“ widerrufen? Die App, die ihn benutzt, kommt dann nicht mehr hinein.`,
  scopes: { read: 'liest dein Training', calendar: 'nur der Kalender', invite: 'lädt hierher ein' } as Record<string, string>,
};

const en: typeof de = {
  title: 'Keys for other apps',
  sheetTitle: 'What other apps may read',
  count: (n) => (n === 0 ? 'None' : `${n} active`),
  intro: 'With a key, another app can read what is planned and what you trained, a start page such as vorzimma or an iPhone shortcut for example. It can do nothing else: no login, no changes, no Garmin key.',
  add: 'Create a new key',
  label: 'What for?',
  labelHint: 'e.g. start page',
  mayRead: 'May read: planned sessions, all activities with duration, distance, intensity and load, your season goal and how ready you are today.',
  validity: 'Valid',
  untilRevoked: 'until revoked',
  days: (n) => `${n} days`,
  create: 'Create key',
  createdTitle: (label) => `Key for “${label}”.`,
  onlyNow: 'It is shown only now: copy it into the other app.',
  theKey: 'The new key',
  lastUsed: (date) => `last used on ${date}`,
  neverUsed: 'never used',
  expires: (date) => `valid until ${date}`,
  revoke: 'Revoke',
  revokeConfirm: (label) => `Revoke the key “${label}”? The app that uses it can no longer get in.`,
  scopes: { read: 'reads your training', calendar: 'the calendar only', invite: 'invites people here' },
};

export const useApiKeysT = () => (useI18n().lang === 'de' ? de : en);
