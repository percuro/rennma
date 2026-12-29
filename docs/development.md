# Development

```
backend/    FastAPI, SQLAlchemy 2, Alembic, unittest   (Python 3.13)
frontend/   React 19, TypeScript, Vite, TanStack Query, Vitest
e2e/        Playwright end-to-end tests against a running instance
Dockerfile  single image: builds the frontend, serves it and the API (/api) with uvicorn
```

| Where | What |
|---|---|
| `backend/app/services/garmin_client.py` | Asks Garmin: the key for a token of a day, the token for activities; one request a second |
| `backend/app/services/garmin_sync.py` | When and what is fetched: the last 14 days every two hours, everything older once. Runs in a loop started by `app/web.py` |
| `backend/app/services/garmin_activities.py`, `activity_groups.py` | One entry of Garmin's list into the columns of an activity; the group whose colour it wears |
| `backend/app/services/garmin_service.py`, `secret_box.py` | Entering, checking and removing a key; encryption with `SECRETS_KEY` (see [garmin.md](garmin.md)) |
| `backend/app/services/history_service.py` | The sums for *Today* and *History* |
| `backend/app/services/planning/` | The rule book for planning, a pure library: no database, no clock (see [groundwork.md](groundwork.md), German) |
| `backend/app/services/plan_service.py`, `plan_weeks.py`, `plan_matching.py` | Goal, profile and stored weeks; the job of Sunday evening; which activity did which session (worked out when reading, never stored) |
| `backend/app/services/plan_blocks.py`, `plan_races.py` | A plan without a race and its renewal; the races along the way |
| `backend/app/services/garmin_days.py`, `recovery_service.py` | Nights and days from Garmin's answers; how ready the person is and the suggestion |
| `backend/app/services/planning/today.py`, `advice.py`, `night.py`, `illness.py`, `injury.py`, `vacation.py`, `cycle.py`, `evening.py` | The rules of the balance of the day, pure like the rest of the rule book |
| `backend/app/services/balance_service.py`, `adaptation.py`, `adapted.py` | The balance of the day put together; a planned session made easier, moved, replaced or left out, and all of it taken back |
| `backend/app/services/health_service.py`, `effort.py` | Illness, injury, vacation and period, stored encrypted with `SECRETS_KEY`; how hard a session was. Neither the plan nor a key for other apps ever names a reason |
| `backend/app/services/challenge_service.py`, `challenges.py` | The challenge of the day: the ready ones, the own ones, the three to choose from; ticked, counted over the day or read from the watch |
| `watch/`, `spike/` | Groundwork for the watch and the probe that recorded Garmin's answers; the app uses neither |
| `backend/app/services/overview_service.py`, `intensity.py`, `token_service.py`, `app/api/contract.py` | What other apps read with a key, the keys, and the check that this part of the API stays as it is (see [api.md](api.md)) |
| `backend/app/errors.py` | `AppError`: every intended error has a stable `code` and `params` |
| `frontend/src/pages/` | `TodayPage`, `PlanPage`, `PlannedSessionPage`, `PlanSetupPage` with its steps in `setup/`, `ReviewPage`, `HistoryPage`, `GalaxyPage`, `ActivityPage`, `RecoveryPage`, `DnaPage` and the pages for accounts; `ProfilePage` and `AdminPage` are rows, their sheets are in `account/` and `admin/` |
| `frontend/src/pages/today/`, `components/EntryForm.tsx` | The card with the balance and its parts; the sheet in which an illness, an injury, a vacation or a period is entered |
| `frontend/src/galaxy/` | The training galaxy: `space.ts` puts every workout in its place (pure), `painter.ts` and `galaxy.ts` draw and turn it (WebGL). The same files as in vorzimma, except for the views |
| `frontend/src/components/Columns.tsx`, `series.ts` | The column charts and the fixed colour of each group |
| `e2e/stubs/garmin.py` | A stand-in for Garmin in the end-to-end tests (standard library only) |
| `frontend/src/i18n/de.ts`, `en.ts` | All interface texts, including those for error codes |
| `frontend/src/lib/format.ts` | Formatting by language |
| `brand.json` | Product name, read by the interface, the server and the tests (see [renaming.md](renaming.md)) |
| `frontend/src/styles/`, `frontend/src/components/Icons.tsx` | Styles in five layers and the icon set (see [design-language.md](design-language.md)) |
| `frontend/src/app/icon.svg` | App icon; `node scripts/icons.mjs` in `frontend/` writes the files in `public/` (needs `rsvg-convert`), `badge.svg` among them, the small sign of a notification on Android |
| `backend/app/services/balance_notices.py`, `push_service.py`, `webpush/`, `frontend/src/sw.ts` | [Notifications](notifications.md): when one is due, the devices, the sending, and the service worker that shows it |

Everybody sees only their own training; there are no groups and nothing is shared between accounts.

## Backend

```bash
python3.13 -m venv .venv && .venv/bin/pip install -r backend/requirements-dev.txt
cd backend
export DATABASE_URL=sqlite:///./app.db PUBLIC_URL=http://localhost:5173 DEFAULT_TIMEZONE=Europe/Vienna
export SECRETS_KEY=$(openssl rand -base64 32 | tr '+/' '-_')   # keep it, or the keys entered are lost
../.venv/bin/alembic upgrade head
../.venv/bin/uvicorn app.web:application --reload --port 8000   # prints a setup token
```

Set `API_DOCS=true` to get the OpenAPI documentation at `http://localhost:8000/api/docs`. To try e-mail without a mail server, set `MAIL_FROM=App <noreply@example.org>` and `MAIL_DIR=/tmp/mail`: every mail lands there as an `.eml` file.

Tests and checks:

```bash
scripts/test.sh                 # every test module at the same time, about ten seconds
scripts/test.sh garmin_sync     # one of them: tests/test_garmin_sync.py
../.venv/bin/ruff check . && ../.venv/bin/ruff format --check .
```

To see data without a Garmin key, start the stand-in (`python3 e2e/stubs/garmin.py 5601` from the top of the repository), start the backend with `GARMIN_URL=http://127.0.0.1:5601` and enter the key `e2e-full-1` in the profile: over a year of made-up training. **Real training never goes into this repository**, neither as test data nor as a picture; a database with it lies outside the folder.

Database changes: edit the models in `app/models/`, then `../.venv/bin/alembic revision --autogenerate -m "…"` and review the generated file in `alembic/versions/`. `alembic check` must report that the migrations match the models.

## Frontend

```bash
cd frontend
npm ci
npm run dev      # http://localhost:5173, proxies /api to the backend on :8000
npm test         # Vitest
npm run lint
npm run build
npm run check:bundle   # size budget of the app start (after the build)
```

`PUBLIC_URL` must be the address in the browser (`http://localhost:5173` with the Vite dev server), otherwise changes are rejected by the CSRF protection.

## End-to-end tests

Against the built image (`e2e/local.sh` below does all of this in one go):

```bash
docker build -t app:dev .
docker run -d --name app-e2e -p 8000:8000 -e PUBLIC_URL=http://localhost:8000 \
  -e SECRETS_KEY=$(openssl rand -base64 32 | tr '+/' '-_') app:dev
export E2E_SETUP_TOKEN=$(docker logs app-e2e 2>&1 | grep -E '^    [A-Za-z0-9_-]{20,}$' | tail -1 | tr -d ' ')
cd e2e && npm ci && npx playwright install chromium webkit
E2E_BASE_URL=http://localhost:8000 npx playwright test
```

The mail tests need an instance that writes its mails to a directory the tests can read: start the container with `-e "MAIL_FROM=App <noreply@example.org>" -e MAIL_DIR=/mail -v /tmp/mail:/mail` (the directory writable for the container, e.g. `mkdir -m 777 /tmp/mail`) and set `E2E_MAIL_DIR=/tmp/mail`. Without it they are skipped.

The tests of the import (`garmin.spec.ts`) need the stand-in for Garmin where the instance reaches it: `python3 e2e/stubs/garmin.py 5601` on the host network, the instance started with `GARMIN_URL=http://127.0.0.1:5601`, and `E2E_GARMIN=http://127.0.0.1:5601`. Without `E2E_GARMIN` they are skipped, and the design tests check the pages without activities.

The tests of the login through a provider (`oidc.spec.ts`) need Dex next to the instance, both on the host network so browser and backend reach the issuer at the same address:

```bash
docker run -d --name dex --network host -v "$PWD/e2e/oidc/dex.yaml:/etc/dex/config.yaml:ro" \
  ghcr.io/dexidp/dex:v2.46.1 dex serve /etc/dex/config.yaml
docker run -d --name app-e2e --network host -e PUBLIC_URL=http://localhost:8000 -e REGISTRATION=open \
  -e TERMS_URL=https://example.org/terms -e OIDC_ISSUER=http://localhost:5556/dex -e OIDC_CLIENT_ID=app \
  -e OIDC_CLIENT_SECRET=app-e2e-secret -e OIDC_LABEL=Dex -e SECRETS_KEY=$(openssl rand -base64 32 | tr '+/' '-_') app:dev
E2E_OIDC=1 E2E_BASE_URL=http://localhost:8000 npx playwright test
```

Without `E2E_OIDC=1` they are skipped. The backend unit tests use an in-process fake provider (`backend/tests/oidc_fake.py`).

What the specs in `e2e/tests/` cover:

| Spec | What |
|---|---|
| `garmin` | entering a key (a wrong one, too), the import, *Sync now*, Garmin down, a key that ends soon, removing it, the spans of the history, older pages, an old activity without zones, a second person who sees none of it |
| `mail` | messages, against an instance that writes them to a directory (see above) |
| `plan` | from the goal to a week, moving, leaving out, ticking off, making it anew, the feed for a calendar, a workout file; the readiness and the nights, also of a watch Garmin is still learning |
| `balance` | the balance of the day: how one feels first, the night with Garmin, an illness, an injury, a vacation, the period, the challenges and counting them; that nobody else reads any of it. Run it a second time with `E2E_TIMEZONE=Asia/Tokyo` for the evening |
| `notifications` | turning them on and off per device, the times, logging out, no permission, the hint on an iPhone, and that the service worker shows what arrives (Chromium only; nothing goes out to a real push service) |
| `galaxy` | from the end of the history into the galaxy, filters, the time, a star, its workout and back to the same star, the list, without any training |
| `keys` | a key for another app: what it reads, what it cannot, revoking |
| `accounts`, `settings`, `oidc` | accounts and invitations, the language, the sheets of the settings and their addresses, login through a provider |
| `design`, `accessibility` | axe on every page and dialog in both schemes, 320 px, chart labels that would collide, focus and titles |

Accessibility: `design.spec.ts` and `accessibility.spec.ts` scan pages and dialogs with axe (WCAG 2.2 AA); see [Accessibility](accessibility.md).

## All of it locally

`e2e/local.sh` builds the image and runs both browser projects against it: Chromium directly, WebKit inside the Playwright container (so it also works where WebKit cannot start on the host). Each runs in three parts, every part against an instance of its own; Dex and the stand-in for Garmin are shared. As many parts run at the same time as there is free memory (about 1.2 GB each) and processors (three each) for; `E2E_JOBS` sets another number. That takes six ports (8000 to 8050, in tens). It uses Podman, or Docker with `ENGINE=docker`. Run it before opening a pull request. CI (`.github/workflows/ci.yml`) runs the same script with Chromium for every pull request; WebKit runs on a maintainer's machine before a release.

Without Docker, run `uvicorn app.web:application` with `FRONTEND_DIST=../frontend/dist` (after `npm run build`) and a fresh database instead. The first run creates the account through the setup page; later runs log in (`E2E_USERNAME`/`E2E_PASSWORD`, defaults in `e2e/global-setup.ts`). Tests that need training enter a key of their own at the stand-in, so they do not depend on each other.

## Conventions

- English for code, comments, docs and commit messages.
- Interface texts live in `frontend/src/i18n/de.ts` (the reference) and `en.ts`; TypeScript and `i18n.test.ts` report missing keys. No text in components.
- Errors the API raises on purpose use `AppError(status, code, english_message, **params)`. Add a text for every new code to both language files.
- Formatting goes through `useFormat()` (by language), never through hard-coded locales.
- What other apps use is marked in `app/api/contract.py`; `test_api_contract.py` compares it with `tests/fixtures/openapi-1.0.json` (written by `scripts/openapi_stable.py`, frozen with the release of 1.0.0). Only add fields.
- Garmin keys never leave the server: no schema that goes to a browser has a field for one, and `test_garmin_key.py` checks the answers and a database dump for them.
- "Today" comes from `DEFAULT_TIMEZONE` through the `Clock` dependency (`app/api/dependencies/clock.py`), never from the server clock. Tests replace it with `FixedClock`.
