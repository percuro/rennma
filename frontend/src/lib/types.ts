export interface Me {
  id: number;
  username: string;
  display_name: string;
  locale: 'de' | 'en' | null;
  role: 'admin' | 'user';
  /** Confirmed address, and one waiting for confirmation */
  email: string | null;
  email_pending: string | null;

  today: string;
  timezone: string;
  /** false: logs in through the OIDC provider only */
  has_password: boolean;
  oidc?: OidcLink | null;
}

/** The account's link to the OIDC provider, as the provider last described it */
export interface OidcLink {
  email: string | null;
  preferred_username: string | null;
  linked_at: string;
}

export interface Meta {
  version: string;
  registration: 'invite' | 'open';
  setup_needed: boolean;
  links: { imprint_url: string | null; privacy_url: string | null; terms_url: string | null };
  /** E-mail is set up: forgotten password, addresses, links by mail */
  mail: boolean;
  /** Passwords can be used */
  password_login: boolean;
  /** Login through an OIDC provider; null = not set up. label: name on the button */
  oidc: { label: string | null } | null;
  /** The household's overview (VORZIMMA_URL); opened from there, the top bar links back */
  vorzimma_url?: string | null;
}

export interface DeviceSession {
  id: number;
  created_at: string;
  last_seen_at: string | null;
  device: string | null;
  current: boolean;
  /** How the session was started */
  auth_method: 'password' | 'oidc';
}

export interface ApiKey {
  id: number;
  label: string;
  scopes: string[];
  created_at: string;
  last_used_at: string | null;
  expires_at: string | null;
  revoked_at: string | null;
}

export interface ApiKeyCreated extends ApiKey {
  /** Shown once */
  token: string;
}

export interface AdminUser {
  id: number;
  username: string;
  display_name: string;
  email: string | null;
  role: 'admin' | 'user';
  is_active: boolean;
  created_at: string;
  last_seen_at: string | null;
  /** false = logs in through the OIDC provider only */
  has_password: boolean;
  oidc_linked: boolean;
}

export interface InvitationCreated {
  id: number;
  purpose: 'signup' | 'password_reset';
  url: string;
  expires_at: string;
  email_sent: boolean;
}

export interface InvitationRead {
  id: number;
  purpose: 'signup' | 'password_reset';
  role: 'admin' | 'user' | null;
  note: string | null;
  email: string | null;
  target_username: string | null;
  created_by_username: string | null;
  created_at: string;
  expires_at: string;
}

/** Open registration with e-mail: the account follows once the link in the mail is used */
export interface RegistrationPending {
  email: string;
}

export type InvitationKind = 'signup' | 'password_reset' | 'verify_email' | 'registration';

export interface InvitationInfo {
  kind: InvitationKind;
  username: string | null;
  /** verify_email, registration: the address being confirmed */
  email: string | null;
  expires_at: string;
}

export type SecurityDetails = Record<string, string | number | boolean | null>;

export interface SecurityEvent {
  id: number;
  created_at: string;
  event: string;
  actor_user_id: number | null;
  actor_username: string | null;
  target_user_id: number | null;
  target_username: string | null;
  /** Only for failed attempts and blocks, shortened: IPv4 /24, IPv6 /48 */
  ip_prefix: string | null;
  details: SecurityDetails;
}

export interface SecurityEventPage {
  events: SecurityEvent[];
  next_before_id: number | null;
  /** SECURITY_LOG_DAYS: how long entries are kept */
  retention_days: number;
}

/** An entry about the own account; an instance admin who acted stays unnamed */
export interface OwnSecurityEvent {
  id: number;
  created_at: string;
  event: string;
  actor: 'self' | 'admin' | null;
  ip_prefix: string | null;
  details: SecurityDetails;
}

export interface OwnSecurityEventPage {
  events: OwnSecurityEvent[];
  next_before_id: number | null;
}

/** The five groups of sports, each with its own colour in the charts */
export type SportGroup = 'swim' | 'bike' | 'run' | 'strength' | 'other';
export type Span = '4w' | '12w' | 'year';

export interface ActivityRow {
  id: number;
  /** Garmin's kind, e.g. "indoor_cycling" */
  type_key: string;
  group: SportGroup;
  /** On the clock of the place, without a zone */
  started_local: string;
  seconds: number;
  meters: number | null;
}

/** null = Garmin has no value for it */
export interface Activity extends ActivityRow {
  moving_seconds: number | null;
  climb_meters: number | null;
  heart_rate: number | null;
  max_heart_rate: number | null;
  /** Seconds in the five heart rate zones */
  zones: number[] | null;
  load: number | null;
  power: number | null;
  normalized_power: number | null;
  sets: number | null;
  reps: number | null;
}

export interface ActivityPage {
  activities: ActivityRow[];
  next_before: string | null;
}

/** A day, a week or a month with its time by group; groups without any are left out */
export interface Bucket {
  start: string;
  end: string;
  seconds: number;
  parts: { group: SportGroup; seconds: number }[];
}

export interface Today {
  date: string;
  days: Bucket[];
  seconds: number;
  /** Six weeks, the running one last; load: null = Garmin has none for that week */
  weeks: (Bucket & { load: number | null })[];
  last: ActivityRow | null;
}

export interface History {
  span: Span;
  unit: 'week' | 'month';
  start: string;
  end: string;
  seconds: number;
  meters: number;
  count: number;
  buckets: Bucket[];
  groups: { group: SportGroup; count: number; seconds: number; meters: number }[];
}

export interface Garmin {
  state: 'none' | 'ok' | 'expired' | 'refused';
  hint: string | null;
  expires_on: string | null;
  days_left: number | null;
  expires_soon: boolean;
  /** UTC */
  last_sync_at: string | null;
  /** Code of why the last attempt failed */
  error: string | null;
  /** A sync is asked for or running */
  busy: boolean;
  /** Everything older is still coming in */
  importing: boolean;
  activities: number;
  first_day: string | null;
}
