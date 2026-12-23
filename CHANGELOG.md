# Changelog

## 0.1.0-rc.3 (not released)

- **A plan without a race:** base, threshold, VO₂max, keeping form or coming back, for a sport (triathlon too) over 4, 8, 12 or 16 weeks or until further notice; then it renews itself every twelve weeks until a race is entered. The app suggests a focus from your last weeks and says why. The last week is an easier one.
- **Races along the way:** as many as you like, in another sport too, with or without a main race. A few easier days before, the race counts as a hard session with its load, easy days after; the build goes on. Plans with a main race and no others stay as they were.
- **Setting up the plan in steps** instead of one long form: every row says what is set, and is changed on a page of its own.
- **Weekly review:** planned and done side by side, by day and sport, with what stands out.
- **Training DNA:** load and recovery as two strands, a rung for every day, over four or twelve weeks. A day without values stays a gap.
- **Training galaxy** on the history page, as in vorzimma: every workout a star. A star opens its workout, and the way back leads to the same star.
- **Profile and administration** are rows that say what is set; each opens a sheet of its own, with an address. Deleting stands last in the sheet of what it deletes, and people are invited with one button. Nothing you could do before is gone.
- The rule book is version 1.2; what is only a habit and not a finding is still marked as one. See [docs/trainingsplanung-quellen.md](docs/trainingsplanung-quellen.md).
- Migration 0005 runs at the start; it only adds.

## 0.1.0-rc.2 (not released)

- **Look:** the shared design language v8: panes of glass in a light and a dark scheme, *Today* made of tiles that open their details. The appearance (like the device, light, dark) is chosen in the profile, for this device.
- **From vorzimma and back:** an address with `?via=provider` starts the login at the provider at once and comes back to the same page; with `VORZIMMA_URL` set, a tab opened from vorzimma links back to it.
- **Keys for other apps:** a key reads what is planned and done on a day or on several days, for a start page such as vorzimma; it can do nothing else. All workouts in one answer too, each with its sport, length and how hard it was. See [docs/api.md](docs/api.md).

- **Plan:** a goal with its date, the sports you train with (months, sessions a week), days and hours; from them the frame of the season and, every Sunday evening or on demand, the sessions of the next week. A session can be moved within its week, left out or ticked off; making a week anew never touches what is done, moved or left out. Activities are matched with the sessions by day and sport.
- **A session:** its stretches with targets for heart rate, pace or watts, from your own thresholds or your zones at Garmin, and why it is there, with the sources. As a workout file too, **not tried on a device yet**.
- **The plan in your calendar:** an address to subscribe to, with a key that opens nothing else.
- **Recovery:** sleep, HRV, resting heart rate and Body Battery of the last seven days; how ready you are today, from your own impression and your HRV against your own range; a suggestion for today's session that never changes the plan. **The first import of these values from the real Garmin has not been run yet.**
- **Today** starts with the goal and its countdown, then today's session, the readiness, the volume and the load.
- *My data* and deleting the account include the plan and the new values. Migrations 0003 and 0004 run at the start.

## 0.1.0-rc.1 (not released)

- **Accounts:** first-run setup, invitations, passwords or your own OpenID Connect provider, devices, security log, download and deletion of your data; taken over from vorzimma.
- **Garmin:** everybody enters their own key with the day it ends. It is checked at Garmin, stored encrypted and never shown again; the app warns 14 days before the end. See [docs/garmin.md](docs/garmin.md).
- **Import:** everything there is, page by page and resumable; then every two hours the last 14 days, and with *Sync now*. Changes and deletions of these days are taken over.
- **Today:** training time of the running week by sport, load over six weeks, the last session.
- **History:** four weeks, twelve weeks or a year, by sport, with all activities.
- **Activity:** what Garmin measured, and the time in the heart rate zones.
