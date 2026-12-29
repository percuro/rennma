# rennma

> **rennma** (REN-mah): Austrian for "let's run".

A small, self-hosted training log. It fetches your activities from Garmin Connect with your own key, plans your weeks towards a goal by fixed, documented rules, and shows what you did.

> Status: **1.0.0-rc.1**, the last trial before 1.0.0, in the author's household. Everything on this page works and is tested. What other apps build on, the settings, the export and the data volume stay compatible until 2.0; see [Stability](docs/api.md#stability).

## What it does

- **Today:** today's training first, then the balance of the day, the goal and its countdown, the training time of the running week against the plan, and whether the load is more or less than usual.
- **The balance of the day:** in the morning first how you feel, then the night, and what that means for today's session: make it easier, move it or leave it. Without a plan it says how hard, how long and at which heart rate. In the evening what was planned and done, steps and floors against your own mean, and what tomorrow brings. An illness, an injury, a vacation and, if you switch it on, the period count too. A challenge a day if you like, ticked or counted on the way, without streaks.
- **A notification** when the balance is there, morning and evening, per device; off until you turn it on. It names no value and no reason.
- **Plan:** a goal, the sports you train with, your days and hours. The next week is made every Sunday evening from what you really trained. Move a session, leave it out or tick it off; what you decided stays. After a break it asks whether to go on or to start lighter.
- **A session:** its stretches with targets for heart rate, pace or watts, and why it is there, with the sources. As a workout file (not tried on a device yet) and, for the whole plan, as a calendar to subscribe to.
- **Recovery:** sleep, HRV, resting heart rate and Body Battery, your own impression, and from impression and HRV a suggestion for the day. It never changes the plan by itself.
- **History:** four weeks, twelve weeks or a year, with the time by sport, the distance and every activity there is.
- **An activity:** duration, distance, pace or speed, climb, heart rate, load, power, sets, and the time in the five heart rate zones. What Garmin has no value for is said openly.
- **From Garmin by itself:** everything there is on the first day, then every two hours what is new. See [docs/garmin.md](docs/garmin.md).
- **Only what is needed:** where you started and the title of an activity (it usually names the place) are not stored.
- **Your key stays on the server,** encrypted and never shown again. The app warns two weeks before it ends.
- **Every person has their own login,** their own key and sees only their own training; admins invite others with a one-time link and see nobody's training.
- **Login through your own provider** (optional): Authelia, Authentik, Pocket ID, Keycloak or any other OpenID Connect provider, next to passwords or instead of them. See [docs/oidc.md](docs/oidc.md).
- **Your data stays yours:** download everything stored about your account, or delete it.
- **German and English**, light and dark, installable on iPhone, Android and desktop.
- **Small footprint:** one container, one SQLite file, no external service besides Garmin and, for notifications, the push service of your browser.

## Roadmap

- **1.0** accounts and login, the import from Garmin, today, plan, history, recovery; what other apps build on stays compatible ([Stability](docs/api.md#stability))
- **next** sessions entered by hand, the plan on the watch (`watch/` is groundwork, nothing feeds it yet), laps

Notes on the rules for planning and their sources, in German: [docs/groundwork.md](docs/groundwork.md) and [docs/trainingsplanung-quellen.md](docs/trainingsplanung-quellen.md).

## Documentation

- [Self-hosting](docs/self-hosting.md): install, reverse proxy, updates, backup and restore
- [Configuration](docs/configuration.md): all environment variables
- [Garmin](docs/garmin.md): the key, what is read and stored
- [Notifications](docs/notifications.md): morning and evening, what they say, which devices
- [Keys for other apps](docs/api.md): what another app can read of your training
- [Login through your own provider](docs/oidc.md)
- [Development](docs/development.md): running and testing from source
- [Design language](docs/design-language.md), [Accessibility](docs/accessibility.md)
- [Manual checks](docs/manual-checks.md): what is tried by hand on an iPhone before a release
- [Renaming](docs/renaming.md)

## Sibling projects

[vorzimma](https://github.com/percuro/vorzimma) (the household's overview), [kochma](https://github.com/percuro/kochma) (kitchen), [pomale](https://github.com/percuro/pomale) (habits), [machma](https://github.com/percuro/machma) (chores), [fahrma](https://github.com/percuro/fahrma) (shared cars), [leistma](https://github.com/percuro/leistma) (money and pension) and [teilma](https://github.com/percuro/teilma) (shared expenses) are by the same author: hosted the same way, under the same license, and built with the same [design language](docs/design-language.md) in a different character. Each works on its own; together they show the day in vorzimma ([how to set them up](https://github.com/percuro/vorzimma/blob/main/docs/suite.md)). rennma started from the accounts of vorzimma.

rennma is not affiliated with or endorsed by Garmin.

## License

Source-available under the [PolyForm Noncommercial License 1.0.0](LICENSE) with an [addendum](LICENSE-ADDENDUM.md):

- **Free** for personal use and for non-profit organisations, including clubs and associations, also when they host it for their members.
- **Commercial use requires a license**: for example offering it as a paid hosted service or using it inside a company. See [COMMERCIAL.md](COMMERCIAL.md).

Contributions are welcome under the [Contributor License Agreement](CLA.md); see [CONTRIBUTING.md](CONTRIBUTING.md).
