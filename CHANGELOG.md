# Changelog

## 1.0.0 (2026-12-29)

The first stable release. Tried as 1.0.0-rc.1 in the author's household; since then only the version and the docs have changed.

- **One invitation for all apps:** an admin of the instance who connects vorzimma can let it give others an account here. Whoever gets an invitation in vorzimma then comes to a single page here: it says what vorzimma may do, makes the account and connects, in one go. Before, that was a link of its own, an account and connecting, one after the other. See [docs/api.md](docs/api.md#inviting-somebody-from-there).
- **An invitation with an account that is there:** opened with the login provider, a link for a new account no longer says that this login already belongs to an account; it logs in with that account, and the link can still be used by somebody else.
- After logging in with the provider, the page that was asked for opens, not always the start page.
- **Today starts with today's training.** What is planned, what is suggested instead and why stand first; the balance of the day follows. Ill, injured and vacation are one line that opens. The load is said in words (*as usual*, *more than usual*) next to its number; the comparison ends yesterday as long as nothing was trained today, so a morning no longer looks like a drop.
- **After a break** of ten days or more, rennma asks once: *go on as planned* or *start lighter*. Starting lighter makes the next weeks from where you are now. A session you missed is named for a day, with a day it could move to if there is one, and nothing is ever made up for by itself.
- **Not a good day?** On the day of a session its page leads to how you feel, ill or injured, instead of only *leave out*.
- **The long run** says why it is not longer: no run in the plan is more than a tenth longer than your longest of the last 30 days.
- **The Garmin key, step by step:** where it is, how long to choose and where it goes. How long it is valid is one tap instead of a date to work out.
- **Less at once:** the files for a device are folded away and marked as untested, the galaxy is a line at the end of the history.
- **The same words in all apps of the household,** and one way to share a link, as a QR code too.
- A long press on the app's icon opens the plan of the week or *I am ill* (Android and desktop).
- **What stays until 2.0** is written down in [docs/api.md](docs/api.md#stability): what a key can read, how a start page connects, the settings, the data.
- Migration 0009 runs at the start; it only adds. An older version does not start on the new data: to go back, use the copy from before the update.

## 0.1.0-rc.7 (2026-12-28)

- **Connected with a tap:** with `VORZIMMA_URL` set, vorzimma, the household's overview, no longer needs a key copied over. It opens rennma, rennma says in words what vorzimma may read, and after *Connect* it goes back. The connection is listed in the profile under the keys for other apps and can be ended there or in vorzimma. It reads what a key could read before, nothing more; see [docs/api.md](docs/api.md#connecting-vorzimma).
- Fixed: in Safari, a tap on a link that leads out of the app could be undone by the app loading itself again.
- Fixed: a key that was withdrawn but is still in use elsewhere could lock out the valid keys that come from the same address, for a quarter of an hour at a time.
- **The first version to install without building it:** the image is `ghcr.io/percuro/rennma`, for amd64 and arm64, signed; see [Installation](docs/self-hosting.md).
- Updated packages, among them FastAPI 0.168, SQLAlchemy 2.1.10, cryptography 51, Python 3.13.18 in the image, React Query and Vite 8.4. What every page needs is now a file of its own, so an update of the app loads less anew.
- No migration.

## 0.1.0-rc.6 (not released)

- **Vacation** beside ill and injured: a first and a last day, also ahead of time, and what is possible there. What is not possible is left out or replaced, with one tap for the whole week or session by session; later weeks are planned around it, races stay, and nothing is made up for afterwards. It ends by itself, or with *back again*. It says nothing about your health, and other apps are not told.
- **The challenge through the day:** once chosen it stands first on *Today*. What is done several times a day is counted with one tap each (*2 of 3*), also your own challenges; for steps and floors it says what is still missing and as of when, with *sync now* beside it.
- Migration 0008 runs at the start; it only adds.

## 0.1.0-rc.5 (not released)

- **Notifications:** in the morning as soon as the night is there (at the latest at 9:00), in the evening at 20:30; both times can be changed. Turned on per device in the profile, morning and evening apart, off until then. They say the same to everybody, without values and without reasons. On an iPhone only with rennma on the home screen. **Not tried on a real phone yet.** See [docs/notifications.md](docs/notifications.md).
- In the morning Garmin is asked every 15 minutes from 5:00 on until the night is there.
- **For vorzimma:** `GET /api/v1/overview/today` has the balance of the day in short: the suggestion and the chosen challenge, never why. See [docs/api.md](docs/api.md).
- New settings, all optional: `PUSH_ENABLED`, `PUSH_CONTACT`, `PUSH_ALLOWED_HOSTS`. The server needs outgoing HTTPS to the push services of Google, Apple, Mozilla and Microsoft.
- Migration 0007 runs at the start; it only adds.

## 0.1.0-rc.4 (not released)

- **The balance of the day** stands first on *Today*. In the morning it asks how you feel, then shows the night and says what that means for today's session: *make it easier*, *move it* or *leave it as it is*. Nothing changes by itself, everything can be taken back, and the targets and the calendar follow. In the evening it shows what was planned and done, steps and floors against your own mean of four weeks, Body Battery and stress, and what tomorrow brings, with a bedtime that fits.
- **Without a plan** it says how hard today should be, how long and at which heart rate, from your last weeks. With too little history it only says *easy*.
- **Illness and injury:** entered with a few taps. An illness means a pause and a few easy days afterwards; an injury counts sport by sport, and what cannot be done is replaced or left out. rennma makes no diagnosis and says when to see a doctor.
- **Period:** off until you switch it on in the profile. It explains a day and decides nothing by itself.
- **How hard was it?** After a session, from 0 to 10. A session that felt hard counts as a hard one.
- **Challenge of the day:** three to choose from in the morning, one or none. Fifteen ready ones that can be switched off, and your own. No streaks, no points.
- **Only you see what you enter here.** Illness, injury and period are stored encrypted, can be deleted one by one, are part of *My data*, and are neither in the plan nor in what other apps read with a key.
- Steps, floors, stress and the times of sleep are now fetched from Garmin too. **Their first import from the real Garmin has not been run yet.**
- The rule book is version 1.3. Migration 0006 runs at the start; it only adds.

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
