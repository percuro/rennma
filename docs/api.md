# Keys for other apps

Other apps can read a person's training days with a key: a start page for the household such as vorzimma, Home Assistant or a shortcut shows what is planned today, what was done and how the week goes. A key can do nothing else, except let somebody in if an admin of the instance allowed that while [connecting](#inviting-somebody-from-there). It cannot log in, change the plan, read the Garmin key or the account, or create other keys.

## Creating a key

In the profile, under **Keys for other apps**: give it a name ("Start page") and choose how long it is valid (30, 90 or 365 days, or until revoked). The key is shown once; copy it into the other app. The server keeps only a hash of it.

| May | Allows |
|---|---|
| read | `GET /api/v1/overview/today`, `GET /api/v1/overview/days`, `GET /api/v1/overview/workouts` |
| calendar | `GET /api/v1/plan/calendar.ics` (created on the page *Goal and training*, see below) |
| invite | `POST /api/v1/connect/invitations` (only by [connecting](#inviting-somebody-from-there), from 1.0.0) |

A key belongs to its person and answers for them alone. When the person is deactivated or deletes the account, the key stops working. Revoking it in the profile takes effect at once. The profile lists when each key was used last; creating and revoking appear in the person's security log, and a wrong key appears among the failed attempts of the instance.

Each person can have up to 20 keys.

## A day

Send the key as a bearer token, without a cookie:

```sh
curl -H "Authorization: Bearer ak_…" https://training.example.org/api/v1/overview/today
curl -H "Authorization: Bearer ak_…" "https://training.example.org/api/v1/overview/today?date=2026-12-22"
```

It answers for today in the instance's time zone (`DEFAULT_TIMEZONE`), or with `?date=` for tomorrow; any other day is refused.

```json
{
  "date": "2026-12-21",
  "planned": [{ "id": 12, "sport": "run", "kind": "easy", "minutes": 50, "done": false }],
  "done": [{ "id": 345, "sport": "bike", "minutes": 75, "meters": 31000.0, "load": 88, "started_at": "2026-12-21T17:05:00" }],
  "week": { "from": "2026-12-21", "to": "2026-12-27", "minutes_done": 75, "minutes_planned": 360, "load": 88 },
  "last_days": [{ "date": "2026-11-24", "minutes": 50, "load": 60 }],
  "goal": { "name": "Halbmarathon", "date": "2027-04-11", "days_left": 111 },
  "readiness": { "level": "good" },
  "balance": {
    "asks_feeling": false,
    "advice": null,
    "session": "easier",
    "challenge": { "text": "2 Liter trinken", "done": null }
  }
}
```

- `sport` is one of `swim`, `bike`, `run` (with trail running and cross-country skiing), `strength`, `other`; `kind` one of `easy`, `long`, `threshold`, `intervals`, `strength`, `race`. A race of several sports has the sport `other`.
- `planned`: the sessions of the plan on that day. `done` is true once an activity of the same sport on that day was matched with it, or the person ticked it off. Skipped sessions are left out.
- `done`: the activities of that day. `started_at` is the time on the clock of the place, without a zone.
- `week`: Monday to Sunday of the asked day. `minutes_planned` is `null` without a plan for that week.
- `last_days`: always 28 entries, the oldest first, the asked day last.
- `load` is Garmin's training load, rounded. It is `null` where something was trained and Garmin has no load for it, and 0 where nothing was trained. `meters` is `null` when there is no distance.
- `goal` is `null` without a goal that still lies ahead.
- `readiness` is a suggestion for today (`good`, `easy`, `rest`), `null` when there is nothing to base one on, and for tomorrow.
- `balance` is the balance of the day in short, `null` for tomorrow (from 0.1.0-rc.5):
  - `asks_feeling`: rennma still wants to know how the person feels. Until that is answered or skipped, `advice` and `session` are `null`.
  - `session`: on a day with a planned session `easier` or `rest` when that is suggested, otherwise `null`.
  - `advice`: on a day without one `level` (`rest`, `easy`, `steady`, `hard`), and `sport`, `minutes_from` and `minutes_to`, each of them `null` when there is nothing to say about it.
  - `challenge`: the chosen one in the person's language, or `null`; `done` is `null` until they said whether they did it.
  - The reason is never in it: neither an illness, an injury, a vacation or the period, nor anything Garmin measured.

## Several days at once

`GET /api/v1/overview/days?from=2026-12-21&to=2026-12-27` answers for a week or a month. `from` and `to` are both included, at most 62 days at once, past days too; without them it is this week, Monday to Sunday, and with `from` alone the seven days from it. `today` is the instance's today; every day of the range is there, with entries as above.

```json
{
  "today": "2026-12-21", "start": "2026-12-21", "end": "2026-12-27",
  "days": [{ "date": "2026-12-21", "planned": [], "done": [] }]
}
```

## All workouts

`GET /api/v1/overview/workouts` answers with every activity of the person at once, the oldest first, without pages; `?since=2026-01-01` leaves out what was before that day.

```json
{
  "today": "2026-12-21",
  "workouts": [{ "id": 812, "date": "2026-12-20", "sport": "run", "minutes": 42, "km": 7.1, "intensity": 1, "load": 63 }]
}
```

- `sport` and `load` as above; `km` is `null` without a distance.
- `intensity` goes from 0 (easy) to 4 (very hard): the highest of the five heart rate zones in which, or above which, at least a fifth of the time was spent. Older activities have no time in zones; for them it is the zone of the average heart rate, by the person's zones at Garmin, which reads lower for intervals. It is `null` without a heart rate, and for older activities when the person's zones are not known.
- Neither the place, the title nor a heart rate is in it.

## The plan as a calendar

*Plan → Goal and training → Create calendar address* gives an address for a calendar app to subscribe to:

```
https://training.example.org/api/v1/plan/calendar.ics?key=ak_…&lang=en
```

Every session that is not left out is an all-day event with its stretches and targets; `lang` is `de` or `en`. This is the only address that takes a key in the address itself, because calendar apps cannot send a header, and such a key opens nothing but this feed. rennma leaves the key out of its own access log; a reverse proxy in front of it may still write it down. Whoever has the address can read the plan until the key is revoked in the profile.

## Pages to link to

`/today`, `/plan` and `/activities/<id>` with the `id` of an entry in `done`. See [Opened from another app](oidc.md#opened-from-another-app-viaprovider) for `?via=provider`.

## Connecting vorzimma

From 0.1.0-rc.7. With `VORZIMMA_URL` set, vorzimma can ask for its key itself instead of having one copied over. The person starts in vorzimma, rennma opens and says in words what vorzimma may read; one tap later both are connected. The key is an ordinary one with **read**: listed in the profile under the host of `VORZIMMA_URL`, revoked there or in vorzimma.

How it works, for the curious and for other start pages:

1. The start page opens `/connect#state=…&code_challenge=…&scopes=read` in the browser: `state` is random (16 to 128 characters of `A–Z a–z 0–9 _ -`), `code_challenge` the base64url SHA-256 of a secret it keeps (as in PKCE, `S256`). Both are in the fragment, so no server and no log sees them. With `?via=provider` before the `#`, someone logged out goes straight to the login provider.
2. The person agrees. The browser goes to `VORZIMMA_URL/connected#code=…&state=…`, or with `#error=declined&state=…`. The address is the configured one, never one from the request.
3. The start page's server collects the key, once and within two minutes:

```sh
curl -X POST https://training.example.org/api/v1/connect/token -H "Content-Type: application/json" \
  -d '{"code": "…", "code_verifier": "…"}'
# 201 {"token": "ak_…", "scopes": ["read"], "account": "Alex"}
```

A wrong secret uses the code up. Scopes this version does not know are left out, so an older rennma can be connected with a newer start page. `DELETE /api/v1/connect/token` with the key itself revokes it: that is how a start page ends the connection from its side.

### Inviting somebody from there

From 1.0.0-rc.1. An admin of the instance can let the start page give others an account here: then one invitation, made there, is enough for all the apps of the household.

1. The start page also asks for `invite`. rennma says so in words, and only to an admin of the instance; for everybody else the scope is left out of the answer. A key made by hand never has it.
2. When the invited person gets to rennma, the start page's server fetches a one-time link for them with the admin's key. It makes an ordinary account and is valid for half an hour:

```sh
curl -X POST https://training.example.org/api/v1/connect/invitations -H "Authorization: Bearer ak_…"
# 201 {"token": "…", "expires_at": "2026-12-29T10:30:00"}
```

   If they need another one (the half hour is over, or they broke off), send the earlier link along: `{"instead_of": "<token>"}`. That one stops working, so nobody ever holds two. If somebody already came in with it, there is no other one: the answer is 409 `invite_used`, and they come to `/connect` without a link and log in.

3. It opens `/connect` for them as above, with `&invite=<token>` and, if it likes, `&name=…&username=…` as suggestions. rennma shows one page: what the start page may do, and one button that makes the account (with the login provider or a password) and connects. Somebody with an account connects with that one, and the link stays unused.

Nobody sees anything of the other: whoever comes in this way starts with an empty account of their own. At most 20 links a day for each key. It stops working as soon as the owner of the key is no admin of the instance any more, or the key is revoked; what it made stands in the security log.

## Stability

From 1.0 on, rennma follows [Semantic Versioning](https://semver.org/) for everything you can build on. **Stable until 2.0** are:

- **The API you can reach with a key:** everything in the table [above](#creating-a-key), with `POST` and `DELETE /api/v1/connect/token`, and `GET /api/health`. They are marked `x-stability: stable` in the API description.
- **The error format and the codes** [below](#errors).
- **The settings** in [configuration](configuration.md): names, meaning and defaults.
- **The data volume:** every 1.x starts on the data of an earlier one, also of a 0.1.0-rc, and migrates it.

Within 1.x nothing of this is removed or renamed, no request field becomes required, no limit becomes stricter and no field that always had a value becomes null. What may be added: operations, optional request fields, response fields, error codes and values of an enum (another `kind` of session, for example). So **ignore fields and values you do not know** instead of failing on them. A test in every build compares the stable API with the one of 1.0.0.

**Internal** are all other operations under `/api/v1`. They serve the web app and may change in any release; a key cannot reach them. *My data* in the profile is for reading and keeping: what is stored about you is in it, but its structure follows the app.

**Not part of the promise** are the texts for people (`message`, the hints of a session), and the rules by which rennma plans: they follow the evidence and have a version of their own, see [trainingsplanung-quellen.md](trainingsplanung-quellen.md).

## Errors

Errors come as `{"detail": {"code": "…", "params": {…}, "message": "…"}}`.

| Status | Code | Meaning |
|---|---|---|
| 400 | `connect_code_invalid` | Wrong, used or expired code, or the wrong secret for it: start again |
| 401 | `token_invalid` | Unknown, revoked or expired key, or the account is deactivated |
| 403 | `token_not_allowed` | A key cannot use this address |
| 403 | `token_missing_scope` | The key may not do this (`params.scope`) |
| 403 | `instance_admin_only` | Only an admin of the instance can invite: the owner of the key is none (any more) |
| 404 | `connect_off` | `VORZIMMA_URL` is not set |
| 422 | `connect_nothing_known` | None of the scopes asked for exists here |
| 422 | `date_out_of_range` | `date` is neither today nor tomorrow (`params.today`) |
| 422 | `invalid_range` | `to` is before `from` |
| 422 | `range_too_long` | More than 62 days at once |
| 429 | `too_many_attempts` | Too many wrong keys from this address (valid ones go on); wait a quarter of an hour. Or more than 20 invitations in a day with this key |
