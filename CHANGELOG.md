# Changelog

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
