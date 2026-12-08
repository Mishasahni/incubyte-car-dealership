# Car Dealership Inventory System

[![CI/CD](https://github.com/Mishasahni/incubyte-car-dealership/actions/workflows/ci.yml/badge.svg)](https://github.com/Mishasahni/incubyte-car-dealership/actions/workflows/ci.yml)

A full-stack inventory system for a car dealership, built for the Incubyte Software Craftsperson TDD kata. Buyers sign in to a storefront where they browse, search and purchase vehicles; administrators get a separate inventory management console where they add, edit, restock and delete vehicles. Stock changes are safe under concurrent purchases, and all data is stored in PostgreSQL.

| | |
|---|---|
| ![Buyer storefront](docs/screenshots/01-buyer-storefront.jpg) | ![Admin console](docs/screenshots/06-admin-console.jpg) |
## Live Demo

[Open the Car Dealership Inventory System](https://incubyte-car-dealership-amber.vercel.app)
## Contents

- [Features](#features)
- [Tech stack](#tech-stack)
- [Architecture](#architecture)
- [Permissions](#permissions)
- [Getting started](#getting-started)
- [Demo access](#demo-access)
- [Running with Docker](#running-with-docker)
- [Running the tests](#running-the-tests)
- [CI/CD](#cicd)
- [API](#api)
- [Screenshots](#screenshots)
- [Test report](#test-report)
- [Development approach](#development-approach)
- [Known limitations](#known-limitations)
- [My AI Usage](#my-ai-usage)

## Features

- **Accounts:** registration and login with JWT bearer tokens. Passwords are stored as Argon2 hashes. Public registration always creates a regular user.
- **Sign-in and registration:** a split layout with the Masar Auto artwork beside the form, a password visibility toggle, inline validation, and the backend's 8–128 character password rule shown on registration.
- **Two role-specific experiences**, chosen from the role the backend returns:
  - **Buyers** land on the storefront at `/`, "Find your next car".
  - **Admins** land on the "Inventory Management" console at `/admin`. A buyer who opens `/admin` is sent back to the storefront, and the server still checks the role on every admin request.
- **Buyer storefront:**
  - a grid of vehicle cards: 3 columns on wide screens, 2 on tablets, 1 on phones;
  - each card shows make and model, category, price (₹), a stock indicator ("1 left" in amber, "Out of stock" with a disabled button) and Purchase;
  - each card has a side-profile illustration of the body style (sedan, SUV, truck or a generic car), chosen from the category. The backend stores no images, so photographs couldn't be matched reliably to every vehicle.
- **Admin console:**
  - a dark sidebar with an Admin badge and two views: Inventory, and Stock attention (vehicles with one unit or none);
  - a summary strip counted from the inventory (vehicles, units in stock, out of stock);
  - a management table with Purchase, Edit, Restock and Delete on each row.
  - Add and Edit open a side panel, Restock a dialog that explains the units are added to the current stock, and Delete a confirmation that names the vehicle.
  - Admin accounts are created only with a command-line script.
- **Search and filter:** by make or model (case-insensitive substring), category (case-insensitive exact match; a select built from the inventory's categories) and an inclusive price range. `%` and `_` are matched literally. Buyers can also show only vehicles in stock; that filter runs in the browser, because the API has no availability filter.
- **Purchasing:** one unit per purchase. The Purchase button is disabled at zero stock and while a purchase is in flight, and the backend refuses out-of-stock purchases with 409.
- **Concurrency safety:** a purchase is a single conditional `UPDATE … WHERE quantity > 0`, so simultaneous buyers can never oversell. A threaded test (CT-01) proves this against PostgreSQL.
- **Demo access:** optional one-click Buyer and Admin demos for evaluators, controlled by the server. See [Demo access](#demo-access).
- **Responsive and accessible:** checked at 375, 768 and 1280 px with no horizontal scrolling, with labelled inputs, visible focus and keyboard-accessible dialogs.

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.14, FastAPI, SQLAlchemy 2, psycopg 3, Pydantic, PyJWT, pwdlib (Argon2) |
| Database | PostgreSQL 18 |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS 4, React Router, Figtree (Google Fonts) |
| Backend tests | pytest, FastAPI TestClient (HTTPX), pytest-cov, ruff |
| Frontend tests | Vitest, React Testing Library, user-event, jest-dom, v8 coverage, oxlint |
| DevOps | Docker, Docker Compose, nginx, GitHub Actions, GitHub Container Registry |

## Architecture

```
frontend/  React SPA ── fetch + Bearer token ──►  backend/  FastAPI
                                                   ├─ api/routes     HTTP only; map errors to status codes
                                                   ├─ api/deps       get_db, get_current_user, require_admin
                                                   ├─ schemas        request validation, response shapes
                                                   ├─ services       business rules (auth, vehicles, inventory)
                                                   ├─ models         SQLAlchemy tables and CHECK constraints
                                                   └─ scripts        init_db, create_admin, create_demo_accounts
                                                          │
                                                          ▼
                                                     PostgreSQL
```

- **Frontend routes:** `/login` and `/register`; `/`, the buyer storefront (admins are redirected to `/admin`); and `/admin`, the admin console, behind `AdminRoute`. Both inventory pages share one data hook (`useInventory`) and the same design tokens.
- **Routers** stay thin. **Services** hold the rules and raise domain errors (`VehicleNotFoundError`, `OutOfStockError`, `DuplicateEmailError`).
- The role is read from the database on every request, so demoting an admin takes effect immediately.
- **The database is the final safeguard:** `CHECK (quantity >= 0)`, `CHECK (price > 0)` and a unique email.

Planning documents are in [`docs/`](docs): [requirements and traceability](docs/REQUIREMENTS.md), the [test plan](docs/TEST_PLAN.md) and the [development plan](docs/DEVELOPMENT_PLAN.md).

## Permissions

| Endpoint | Signed out | Regular user | Admin |
|---|---|---|---|
| `POST /api/auth/register`, `POST /api/auth/login` | ✅ | ✅ | ✅ |
| `GET /api/auth/demo`, `POST /api/auth/demo/{buyer\|admin}` (only when the server enables demo access) | ✅ | ✅ | ✅ |
| `GET /api/vehicles`, `GET /api/vehicles/search` | 401 | ✅ | ✅ |
| `POST /api/vehicles/:id/purchase` | 401 | ✅ | ✅ |
| `POST /api/vehicles` (add), `PUT /api/vehicles/:id` (update) | 401 | 403 | ✅ |
| `DELETE /api/vehicles/:id`, `POST /api/vehicles/:id/restock` | 401 | 403 | ✅ |

**Our interpretation:**
- The assignment marks only delete and restock as admin-only.
- Its frontend section, however, gives the add, update and delete forms to admins only.
- We read that as the intended permission model, so **add and update are admin-only too** and are enforced on the server.

## Getting started

### Prerequisites

- **Python 3.12 or newer** (developed on 3.14)
- **Node.js 24 LTS** with npm
- **PostgreSQL** (developed on 18) and a superuser login to create the app's role and databases

### 1. Database

Connect as a PostgreSQL superuser, for example `psql -h localhost -U postgres -d postgres`, and create a least-privilege role and two databases:

```sql
CREATE ROLE car_dealership_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
\password car_dealership_app
CREATE DATABASE car_dealership OWNER car_dealership_app;
CREATE DATABASE car_dealership_test OWNER car_dealership_app;
REVOKE CONNECT ON DATABASE car_dealership, car_dealership_test FROM PUBLIC;
```

The tests refuse to run unless the test database's name ends in `_test`, because they empty every table.

### 2. Backend

```bash
cd backend
```

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements-dev.txt
```

```bash
cp .env.example .env
```

Edit `backend/.env`. It's git-ignored; never commit it.
- In `DATABASE_URL` and `TEST_DATABASE_URL`, replace `CHANGE_ME` with the `car_dealership_app` password.
- Set `JWT_SECRET_KEY` to a long random value, for example from `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`.

Then create the tables (safe to repeat) and an admin account. The script asks for the password twice without echoing it; there's deliberately no `--password` option. Running it for an existing regular user promotes that user without changing their password.

```bash
.venv/bin/python -m scripts.init_db
```

```bash
.venv/bin/python -m scripts.create_admin --email admin@example.com
```

Start the API on http://localhost:8000 (interactive docs at `/docs`):

```bash
.venv/bin/uvicorn app.main:create_app --factory --port 8000
```

### 3. Frontend

In a second terminal:

```bash
cd frontend
```

```bash
npm install
```

```bash
npm run dev
```

Open http://localhost:5173.
- The frontend calls `http://localhost:8000` by default; set `VITE_API_URL` in `frontend/.env` to change it.
- The backend allows browser requests only from origins listed in `CORS_ORIGINS`, which defaults to `["http://localhost:5173"]`.

## Demo access

For evaluators, the sign-in page can offer **Explore the demo**, a small section below the form. It opens a dialog with two choices:

- **Explore as Buyer:** browse and search the inventory, see prices and stock, and purchase vehicles.
- **Explore as Admin:** add, edit, restock and delete vehicles.

![Sign-in page with the demo entry](docs/screenshots/15-login-demo-entry.jpg)

**How it works**

- The server signs in one of two dedicated demo accounts through the normal password check, and returns the normal login response.
- The demo passwords stay on the server. They are never sent to the browser, never returned by an API, and never printed.
- Before signing in, the server checks the account's role in the database matches the button: the buyer button can only ever produce a regular-user session.
- Admin requests are still checked against the database role on every call.
- Registration still always creates regular users.

**Setting it up**

1. In the server environment or `backend/.env`, never in git, set dedicated demo credentials: `DEMO_BUYER_EMAIL`, `DEMO_BUYER_PASSWORD`, `DEMO_ADMIN_EMAIL` and `DEMO_ADMIN_PASSWORD`. The passwords must be 8–128 characters. Never use a personal account.
2. Create the accounts:

   ```bash
   .venv/bin/python -m scripts.create_demo_accounts
   ```

   - It creates a regular buyer and a separate admin, and is safe to re-run.
   - It refuses to change an existing account that isn't already that demo account.
   - It prints no passwords.
3. Set `DEMO_ACCESS_ENABLED=true` and restart the API.

**Turning it off:** set `DEMO_ACCESS_ENABLED=false`, or remove the demo credentials, and restart the API. The entry then disappears from the sign-in page; no frontend change is needed.

**Limitations**

- While demo access is on, anyone who can reach the site can open the demo admin session. The demo admin can change or delete every vehicle in that database.
- Use it only with a separate demo database holding no real data, and expect other visitors to change it.
- Demo sign-in isn't rate-limited (the API has no rate limiting).
- No deployed demo exists yet; these steps were verified locally.

## Running with Docker

The whole stack (PostgreSQL, the API and the frontend) runs with one command. Only Docker is needed.

```bash
cp .env.example .env    # then replace both CHANGE_ME values
docker compose up --build
```

- Frontend: http://localhost:8080
- API docs: http://localhost:8000/docs, health check: http://localhost:8000/health

The API container creates any missing tables on start and runs as a non-root user. Both images have health checks, and the frontend waits for a healthy API. `.env` is git-ignored; `docker compose` refuses to start if either secret is missing. Create an admin with `docker compose exec api python -m scripts.create_admin --email admin@example.com`. `docker compose down` stops everything; add `--volumes` to also delete the database.

## Running the tests

```bash
cd backend && .venv/bin/python -m pytest --cov=app --cov=scripts
```

```bash
cd frontend && npm test
```

Coverage for the frontend: `npm run coverage`. Lint: `.venv/bin/ruff check .` in `backend/`, and `npx oxlint` in `frontend/`.

## CI/CD

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every push and pull request:

1. **Backend:** `ruff check`, `ruff format --check`, and the full pytest suite against a PostgreSQL 18 service container, failing below 95% coverage.
2. **Frontend:** `npm ci`, oxlint, a type-checked production build (`tsc -b && vite build`) and Vitest with coverage.
3. **Docker:** once both pass, builds the images, starts the stack with `docker compose up --wait` using throwaway secrets, and runs an end-to-end smoke test: health check, frontend and SPA routes, register, log in and list vehicles with the token.
4. **Publish (main only):** pushes `car-dealership-backend` and `car-dealership-frontend` images, tagged `latest` and with the commit SHA, to GitHub Container Registry using the built-in `GITHUB_TOKEN` (no stored secrets).

## API

`/health` is public. All `/api/vehicles` endpoints need `Authorization: Bearer <token>`. Errors use FastAPI's `{"detail": …}` format.

| Method and path | Body | Success | Errors |
|---|---|---|---|
| `GET /health` | — | 200 `{status: "ok", database: "ok"}` | 503 database unreachable |
| `POST /api/auth/register` | `{email, password}` (8–128 chars) | 201 `{id, email, role}` | 409 email taken, 422 |
| `POST /api/auth/login` | `{email, password}` | 200 `{access_token, token_type, user}` | 401, 422 |
| `GET /api/auth/demo` | — | 200 `{enabled, roles}` (never emails or passwords) | — |
| `POST /api/auth/demo/{buyer\|admin}` | — (no password) | 200 `{access_token, token_type, user}` | 404 demo off, 422 unknown role, 503 account not set up |
| `GET /api/vehicles` | — | 200 list (all vehicles, oldest first) | 401 |
| `GET /api/vehicles/search` | query `make`, `model`, `category`, `min_price`, `max_price` | 200 list | 401, 422 (e.g. min > max) |
| `POST /api/vehicles` | `{make, model, category, price, quantity}` | 201 vehicle | 401, 403, 422 |
| `PUT /api/vehicles/:id` | all five fields (full replacement) | 200 vehicle | 401, 403, 404, 422 |
| `DELETE /api/vehicles/:id` | — | 204 | 401, 403, 404 |
| `POST /api/vehicles/:id/purchase` | — (one unit) | 200 vehicle | 401, 404, 409 out of stock |
| `POST /api/vehicles/:id/restock` | `{quantity}` (whole number ≥ 1, added to stock) | 200 vehicle | 401, 403, 404, 422 |

## Screenshots

All screenshots are of the running application against the real backend, with local demo data, captured in the browser at 1280 px unless noted. They are the browser's scaled-down captures, not full resolution.

**Sign-in and registration**

| | |
|---|---|
| ![Sign in](docs/screenshots/11-login-desktop.jpg) Sign in | ![Create account](docs/screenshots/12-register-desktop.jpg) Create account |
| ![Registration on a tablet](docs/screenshots/13-register-tablet.jpg) Registration, 768 px | ![Sign in on a phone](docs/screenshots/14-login-phone.jpg) Sign in, 375 px |
| ![Demo entry](docs/screenshots/15-login-demo-entry.jpg) Sign in with demo access on | ![Demo dialog](docs/screenshots/16-demo-dialog.jpg) Explore the demo |

**Buyer storefront**

| | |
|---|---|
| ![Storefront](docs/screenshots/01-buyer-storefront.jpg) Storefront | ![Search results](docs/screenshots/02-buyer-search-results.jpg) Search: SUVs from ₹15,00,000 |
| ![Purchase confirmed](docs/screenshots/03-buyer-purchase-confirmed.jpg) Purchase confirmed | ![Tablet](docs/screenshots/04-buyer-tablet.jpg) Tablet, 768 px |
| ![Phone](docs/screenshots/05-buyer-phone.jpg) Phone, 375 px | |

**Admin console**

| | |
|---|---|
| ![Admin console](docs/screenshots/06-admin-console.jpg) Inventory Management | ![Add vehicle](docs/screenshots/07-admin-add-vehicle-panel.jpg) Add vehicle panel |
| ![Restock](docs/screenshots/08-admin-restock-dialog.jpg) Restock dialog | ![Delete confirmation](docs/screenshots/09-admin-delete-confirmation.jpg) Delete confirmation |
| ![Stock attention](docs/screenshots/10-admin-stock-attention.jpg) Stock attention | ![Admin on a phone](docs/screenshots/17-admin-phone.jpg) Phone, 375 px |
| ![Admin rows on a phone](docs/screenshots/18-admin-phone-rows.jpg) Stacked rows on a phone | |

## Test report

Latest run, 2026-10-26 00:22 IST, at commit `7d3e352`:

| Suite | Result | Coverage |
|---|---|---|
| Backend (pytest against PostgreSQL) | 155 passed | 97% of `app/` and `scripts/` |
| Frontend (Vitest + React Testing Library) | 50 passed | 90% of lines |

Ruff is clean, oxlint reports one warning, and the production build succeeds.

**[docs/TEST_REPORT.md](docs/TEST_REPORT.md)** holds the verbatim output of that run. It also has:
- the CT-01 concurrency results over repeated runs;
- the manual browser checks of the redesigned and the first interface;
- the tests that weren't written.

## Development approach

- **Test-driven development.** Each behaviour started with a failing test that was run and seen failing for the intended reason, then committed (`test: …`). Next came the smallest implementation that passed (`feat:` or `fix: …`).
- **Refactoring.** Most refactoring happened inside green commits, and their messages say so. For example, `feat: add POST /api/auth/login…` moves shared dependencies into `api/deps.py`, and `feat: return 404 when updating…` extracts the `_get_vehicle` lookup that delete, purchase and restock later reuse. There are two separate `refactor:` commits, each made with the full suite passing before and after:
  - sharing the auth-header fixtures across the API tests (during M5);
  - a final pass after the features were finished, mapping service errors to 404 and 409 in one place instead of in each route.
- **Frontend cycles are coarse.** Each frontend milestone is one failing-test commit and one implementation commit, so refactoring there can't be seen separately in the history.
- **The commit messages record what was actually observed.** That includes cases where a test passed on its first run (committed as characterization tests) and a concurrency test whose first version failed only 11 of 20 runs before its harness was fixed.
- **Frontend tests** mock the API module and check what the user sees, using accessible roles and labels.
- **Commits** follow a `type: summary` convention, and every AI-assisted commit ends with a `Co-authored-by` trailer after two empty lines, as the assignment requires.

## Known limitations

- **No database migrations.** `init_db` creates missing tables but never alters existing ones; after a model change, the development tables have to be recreated.
- **Token storage.** The JWT is kept in `localStorage`, which is simple but readable by any script injected into the page. React's escaping is the mitigation. Tokens last 60 minutes and there are no refresh tokens.
- **Email case.** `A@x.com` and `a@x.com` count as different accounts; the case-insensitivity tests were left as lower priority.
- **Restock has no upper limit.** A restock large enough to exceed PostgreSQL's `INTEGER` range would fail with a server error.
- **No purchase history.** A purchase only decrements stock.
- **One lint warning.** The inventory's load-on-open effect (`useInventory`) triggers one oxlint warning (`set-state-in-effect`).
- **Vehicle images are illustrations.** Cards show a drawing of the body style, not a photograph of the vehicle.
- **Two brand names.** Sign-in and registration use the Masar Auto branding, while the inventory pages still show the earlier "DEALERSHIP" wordmark.
- **Third-party artwork.** The Masar Auto image on the sign-in pages is a brand concept credited in the image to its designer (Shaghaf).
- **Web font.** Figtree loads from Google Fonts; without network access the pages fall back to the system font.
- **Not covered by automated tests:**
  - **Lower-priority tests from TEST_PLAN §9:** listed in the test report.
  - **Frontend-to-backend integration:** checked manually in the browser.
- **Co-author address in the early history.** The first 29 commits use the assignment's sample co-author address, `AI@users.noreply.github.com`. GitHub links that address to an unrelated user (`@ai`). Later commits use the vendors' official no-reply addresses (`noreply@anthropic.com` for Claude Code), and the pushed history wasn't rewritten. Details are in `docs/DEVELOPMENT_PLAN.md` §8.2.

## My AI Usage

### Tools used

- **Claude Code** (Anthropic, model Claude Opus 5.5), in the Claude desktop app. The primary tool: the coding agent that worked directly in this repository, used for planning, implementation, tests, debugging and documentation throughout the project.
- **ChatGPT** (OpenAI). A supplementary tool, used outside the repository for:
  - planning;
  - clarifying concepts;
  - reviewing parts of the workflow;
  - formulating and refining some of the prompts I gave Claude Code.

  It did not edit code or run commands in this repository.

### How they were used

- **Planning:** Claude Code read the assignment and drafted `docs/REQUIREMENTS.md`, `docs/TEST_PLAN.md` and `docs/DEVELOPMENT_PLAN.md`. I reviewed them and made the decisions recorded in their decisions register, such as admin-only add and update, the admin CLI and the API contract.
- **Test-driven implementation:** for every milestone, Claude Code wrote the failing tests, ran them and showed me the real failure, then wrote the smallest implementation and re-ran the suites. I approved each milestone's plan and each push.
- **Debugging and investigation:**
  - recovering access to my local PostgreSQL superuser account safely, with a backup and byte-for-byte rollback of `pg_hba.conf`, where I ran every privileged command myself;
  - finding that the assignment's sample co-author email credited an unrelated GitHub user;
  - making the concurrency test fail reliably.
- **Frontend and verification:**
  - Claude Code built the first React UI from a layout I approved.
  - It then redesigned it into a separate buyer storefront and admin console from layouts I approved on a design canvas, and redesigned sign-in and registration around the Masar Auto artwork I supplied.
  - It added the server-controlled demo access I specified.
  - Each time, it tested the flows in a browser against the real backend, fixed the problems it found (such as a validation gap, misaligned cards and a cropped image), and took the screenshots.
- **Prompting and review:** I used ChatGPT to help turn my goals into staged instructions for Claude Code, with explicit stop points for approval. I also used it to clarify concepts and to review parts of the workflow.
- **Git:**
  - every AI-assisted commit names Claude Code as co-author;
  - the first commit (the planning documents) also names ChatGPT, which helped with the planning prompts.

### Reflection

Working on this project taught me the importance of breaking a large problem into smaller, testable steps and being precise when communicating requirements. I realised that giving the correct instructions is only part of the process; it is equally important to check each step and verify that the implementation matches what was intended. AI proved to be a valuable accelerator, helping me make progress more efficiently, but I learned not to treat its output as automatically correct. Reviewing code, checking test results, and inspecting the application throughout development were essential. Some of the issues I encountered could have been avoided by paying closer attention to requirements and verifying changes more carefully. Overall, this experience taught me that effective AI-assisted development requires clear instructions, continuous verification, and personal responsibility for the quality of the final product.

### Evidence

[`PROMPTS.md`](PROMPTS.md) is the readable record of the AI-assisted work.
- It lists every Claude Code session used for this project, with the key prompts quoted verbatim and grouped by stage.
- It links the raw, unedited session exports in [`prompts/`](prompts/).
- Passwords of local test accounts that appear in those logs no longer work; `PROMPTS.md` explains this.
- The ChatGPT conversations aren't included; this section describes what ChatGPT was used for.
