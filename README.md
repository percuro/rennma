# rennma

> **rennma** (REN-mah): Austrian for "let's run".

A small, self-hosted training log. It fetches your activities from Garmin Connect with your own key and shows what you did: the running week, the weeks and months before it, and each session.

> Status: **0.1.0-rc.1**, not released yet. This is the first of four steps: the import, the history and the activities.

## What it does

- **Today:** the training time of the running week, day by day and by sport; Garmin's training load over six weeks; the last session.
- **History:** four weeks, twelve weeks or a year, with the time by sport, the distance and every activity there is.
- **An activity:** duration, distance, pace or speed, climb, heart rate, load, power, sets, and the time in the five heart rate zones. What Garmin has no value for is said openly.
- **From Garmin by itself:** everything there is on the first day, then every two hours what is new. See [docs/garmin.md](docs/garmin.md).
- **Only what is needed:** where you started and the title of an activity (it usually names the place) are not stored.
- **Your key stays on the server,** encrypted and never shown again. The app warns two weeks before it ends.
- **Every person has their own login,** their own key and sees only their own training; admins invite others with a one-time link and see nobody's training.
- **Login through your own provider** (optional): Authelia, Authentik, Pocket ID, Keycloak or any other OpenID Connect provider, next to passwords or instead of them. See [docs/oidc.md](docs/oidc.md).
- **Your data stays yours:** download everything stored about your account, or delete it.
- **German and English**, light and dark, installable on iPhone, Android and desktop.
- **Small footprint:** one container, one SQLite file, no external service besides Garmin.

## Roadmap

- **0.1** accounts and login, the import from Garmin, today, history, activities
- **next** a goal and a training plan from fixed, documented rules, a rating after each session, the plan as a calendar and on the watch
- **later** sleep, heart rate variability and a suggestion for the day

The rules for planning (`backend/app/services/planning/`) and the watch app (`watch/`) are already here as groundwork; nothing in the app uses them yet. Notes on them, in German: [docs/groundwork.md](docs/groundwork.md).

## Documentation

- [Self-hosting](docs/self-hosting.md): install, reverse proxy, updates, backup and restore
- [Configuration](docs/configuration.md): all environment variables
- [Garmin](docs/garmin.md): the key, what is read and stored
- [Keys for other apps](docs/api.md): what another app can read of your training
- [Login through your own provider](docs/oidc.md)
- [Development](docs/development.md): running and testing from source
- [Design language](docs/design-language.md), [Accessibility](docs/accessibility.md)
- [Manual checks](docs/manual-checks.md): what is tried by hand on an iPhone before a release
- [Renaming](docs/renaming.md)

## Sibling projects

[kochma](https://github.com/percuro/kochma) (kitchen), [pomale](https://github.com/percuro/pomale) (habits), [fahrma](https://github.com/percuro/fahrma) (shared cars), machma (chores) and vorzimma (the household's overview) are by the same author: hosted the same way, under the same license, and built with the same design language in a different character. rennma started from the accounts of vorzimma.

rennma is not affiliated with or endorsed by Garmin.

## License

Source-available under the [PolyForm Noncommercial License 1.0.0](LICENSE) with an [addendum](LICENSE-ADDENDUM.md):

- **Free** for personal use and for non-profit organisations, including clubs and associations, also when they host it for their members.
- **Commercial use requires a license**: for example offering it as a paid hosted service or using it inside a company. See [COMMERCIAL.md](COMMERCIAL.md).

Contributions are welcome under the [Contributor License Agreement](CLA.md); see [CONTRIBUTING.md](CONTRIBUTING.md).
