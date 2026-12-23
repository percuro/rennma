/** Formatting for display; depends on the interface language. */

export type Language = 'de' | 'en';

/** Intl locale for a language: the browser's regional variant if it matches (de-AT, en-US …). */
export function intlLocale(lang: Language): string {
  const browser = typeof navigator !== 'undefined' ? navigator.languages ?? [navigator.language] : [];
  return browser.find((l) => l?.toLowerCase().startsWith(lang)) ?? (lang === 'de' ? 'de-DE' : 'en-GB');
}

export interface Format {
  lang: Language;
  /** A calendar day ("2026-12-01" or the start of a timestamp): "01.12.2026" */
  date(iso: string | null | undefined): string;
  /** A moment stored by the server in UTC ("2026-12-01T07:00:00"), in the device's time zone: "01.12.2026, 08:00" */
  moment(utc: string): string;
  /** The weekday of a day, short, for an axis: "Di", "Tue" */
  weekday(iso: string): string;
  /** A day near today: "Di 8.12.", "Tue 8 Dec" */
  short(iso: string): string;
  /** A day in words, for screen readers: "Dienstag, 8. Dezember", "Tuesday 8 December" */
  long(iso: string): string;
  /** A day without its weekday: "14. Dezember", "14 December" */
  dayMonth(iso: string): string;
  /** Several days: "14.–20. Dezember", "14–20 December" */
  range(start: string, end: string): string;
  /** With the year: "Donnerstag, 17. Dezember 2026" */
  longYear(iso: string): string;
  /** Three letters, for an axis: "Dez", "Mär" */
  monthShort(iso: string): string;
  /** "Dezember 2026" */
  month(iso: string): string;
  /** The time of a wall-clock moment without a zone ("2026-12-01T14:00:00"), as it stands: "14:00" */
  clock(local: string): string;
  /** The day of a wall-clock moment, with its year only when it is not this one: "Do., 17. Dez." */
  day(local: string): string;
  /** A moment stored by the server in UTC: only the time if it is today, else with its day */
  recent(utc: string, today: string): string;
  /** With exactly so many decimals: "7,1", "7.1" */
  decimal(value: number, digits: number): string;
  /** A whole number with separators: "48.210", "48,210" */
  number(value: number): string;
}

const utcDay = (iso: string) => {
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number);
  return new Date(Date.UTC(y, m - 1, d));
};

const DASH = '–';

export function createFormat(lang: Language): Format {
  const locale = intlLocale(lang);
  const dates = new Intl.DateTimeFormat(locale, { day: '2-digit', month: '2-digit', year: 'numeric', timeZone: 'UTC' });
  const moments = new Intl.DateTimeFormat(locale, {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  });
  const weekdays = new Intl.DateTimeFormat(locale, { weekday: 'short', timeZone: 'UTC' });
  const longDays = new Intl.DateTimeFormat(locale, { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' });
  const dayMonths = new Intl.DateTimeFormat(locale, { day: 'numeric', month: 'long', timeZone: 'UTC' });
  const longDaysWithYear = new Intl.DateTimeFormat(locale, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
  const monthNames = new Intl.DateTimeFormat(locale, { month: 'long', timeZone: 'UTC' });
  const months = new Intl.DateTimeFormat(locale, { month: 'long', year: 'numeric', timeZone: 'UTC' });
  const shortMonths = new Intl.DateTimeFormat(locale, { day: 'numeric', month: 'short', timeZone: 'UTC' });
  // Read as UTC and shown in UTC: the time stays what the app sent, whatever the device's zone
  const clocks = new Intl.DateTimeFormat(locale, { hour: '2-digit', minute: '2-digit', timeZone: 'UTC' });
  const times = new Intl.DateTimeFormat(locale, { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
  const rowDays = new Intl.DateTimeFormat(locale, { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' });
  const rowDaysWithYear = new Intl.DateTimeFormat(locale, { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
  const numbers = new Intl.NumberFormat(locale);
  // "Di." → "Di": a column is narrow
  const weekday = (iso: string) => weekdays.format(utcDay(iso)).replace(/\.$/, '');
  return {
    lang,
    date: (iso) => (iso ? dates.format(utcDay(iso)) : DASH),
    weekday,
    short: (iso) => {
      const day = utcDay(iso);
      if (lang === 'de') return `${weekday(iso)} ${day.getUTCDate()}.${day.getUTCMonth() + 1}.`;
      return `${weekday(iso)} ${shortMonths.format(day)}`;
    },
    long: (iso) => longDays.format(utcDay(iso)),
    dayMonth: (iso) => dayMonths.format(utcDay(iso)),
    range: (start, end) => dayMonths.formatRange(utcDay(start), utcDay(end)),
    longYear: (iso) => longDaysWithYear.format(utcDay(iso)),
    monthShort: (iso) => monthNames.format(utcDay(iso)).slice(0, 3),
    month: (iso) => months.format(utcDay(iso)),
    moment: (utc) => moments.format(new Date(/[zZ]|[+-]\d\d:\d\d$/.test(utc) ? utc : `${utc}Z`)),
    clock: (local) => clocks.format(new Date(`${local.slice(0, 19)}Z`)),
    day: (local) => (local.slice(0, 4) === String(new Date().getFullYear()) ? rowDays : rowDaysWithYear).format(utcDay(local)),
    recent: (utc, today) => {
      const moment = new Date(/[zZ]|[+-]\d\d:\d\d$/.test(utc) ? utc : `${utc}Z`);
      const day = `${moment.getFullYear()}-${String(moment.getMonth() + 1).padStart(2, '0')}-${String(moment.getDate()).padStart(2, '0')}`;
      return day === today ? times.format(moment) : moments.format(moment);
    },
    decimal: (value, digits) =>
      new Intl.NumberFormat(locale, { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(value),
    number: (value) => numbers.format(value),
  };
}
