# Deploying to Render + Neon

One Docker image serves the API and the built frontend. The database is Neon
Postgres. Secrets live only in the Render dashboard, GitHub secrets and a local
`.env`. The repo is public: never commit a key or a connection string.

## What starts when the container boots
1. `python -m app.core.startup` refuses to boot if `APP_ENV` or
   `DATABASE_URL` is missing, or if `APP_ENV` or `REGISTRATION_MODE` has an
   unknown value. It prints names only, never values.
2. `alembic upgrade head` migrates the database (uses `DATABASE_URL_DIRECT` when
   set, otherwise `DATABASE_URL`).
3. `uvicorn` serves on `$PORT` with `--proxy-headers`, so HTTPS and client
   addresses are read from Render's proxy.

`/health` says the process is alive and never touches the database. Render polls
it every few seconds, so it must be the health check path: polling `/ready`
would keep Neon awake and use up its free compute hours. `/ready` also checks
the database and that migrations are at the code's head; open it once after a
deploy. Do not point an uptime monitor at it.

## One-time setup

### 1. Neon (browser)
1. Open the project, then **Connect**.
2. Copy the **pooled** string (host contains `-pooler`) for `DATABASE_URL`.
3. Turn pooling off in the same dialog and copy the **direct** string for
   `DATABASE_URL_DIRECT`. Migrations should use the direct connection.
4. Both strings must end with `sslmode=require`.

### 2. Render (browser)

**No credit card? Use the manual route (the one used for the live site).** The
Blueprint flow asks for a payment method; a single Docker web service on the
Free plan did not. **New > Web Service** > this repo > Language **Docker** >
Branch `main` > Instance Type **Free** (check the `$0 / month` card is the
selected one, or Render shows an Add Card box) > Advanced: Health Check Path
`/health`, Auto-Deploy **No** > add the environment variables from the table
below, one by one > **Create Web Service**.

**Blueprint route (needs a card on file):**
1. **New > Blueprint**, choose this repo, branch `main`. Render reads
   `render.yaml` and proposes one web service, `medical-super-app`.
2. Fill the values it asks for (all marked secret):
   - `DATABASE_URL`: the pooled Neon string
   - `DATABASE_URL_DIRECT`: the direct Neon string
   - the `AI_...` values: leave them empty for now
3. Click **Apply**. The first build installs and builds the frontend; expect
   several minutes.
4. When the service is live, open its `https://....onrender.com` address.

`autoDeploy` is off on purpose: the workflow below deploys instead, and only
after CI passed. Until it is set up, click **Manual Deploy**.

### 3. Deploy after every merge (GitHub, once)
1. Render > service > **Settings** > **Deploy Hook**: copy the address. It is a
   secret: anyone who has it can deploy.
2. GitHub > repo > **Settings** > **Secrets and variables** > **Actions** >
   **New repository secret**: name `RENDER_DEPLOY_HOOK_URL`, paste, save.
3. Optional, so that signing in is checked too: make an account on the live
   site only for this, with invented details, and add `SMOKE_EMAIL` and
   `SMOKE_PASSWORD` the same way.
4. The first time, run it by hand (next section).

From then on `.github/workflows/deploy.yml` deploys each merge to `main` and
runs `scripts/smoke.py` against the live site. GitHub sends an email when it
fails. If the site itself is broken, see **Roll back**.

### When a deploy stops and asks for a copy of the database
It does that when the new version changes the database, or when it cannot tell
which version is live. The free database can only go back 6 hours.
1. Neon > project > **Branches** > **New branch**, from the main branch, named
   after today's date. Delete the one from last time.
2. GitHub > **Actions** > **Deploy** > **Run workflow**, tick the box, run.

## Check it worked
- `https://<your-service>/ready` returns `{"status":"ready"}`.
- The home page loads and a reload on a deep link such as `/login` still shows
  the app (not a 404).
- Register a user with the invite code and log in. In the browser's developer tools, Application >
  Cookies, the `session` cookie shows **Secure** and **HttpOnly**.
- `https://<your-service>/docs` loads the API documentation.

## Environment variables
| Name | Where | Notes |
|------|-------|-------|
| `APP_ENV` | render.yaml | `production`. Anything but `development` turns on Secure cookies and HSTS |
| `DATABASE_URL` | Render secret | Neon pooled string |
| `DATABASE_URL_DIRECT` | Render secret | Neon direct string, used only for migrations |
| `REGISTRATION_MODE` | render.yaml | `invite`, `closed` or `open`. Unset means `invite` when hosted. `open` on the live demo since 26 Dec (Naya): anyone can make a patient, doctor or student account, always marked synthetic. Decide again before Gate G3 |
| `REGISTRATION_INVITE_CODE` | Render secret | 12+ random characters, shared with testers. Missing or shorter means nobody can register; logins still work |
| `AI_PROVIDER` | render.yaml | `mock` or `live`. When hosted, `mock` never answers: the assistant says it is unavailable. Home shows the assistant only when it can answer. **Before `live`, run `scripts/emergency_check_eval.py` with the chosen model** and read what it misses |
| `AI_BASE_URL`, `AI_MODEL`, `AI_API_KEY` | Render secret | The main provider: any OpenAI-style service. The address is the part before `/chat/completions` and starts with `https://`. Free tiers: synthetic data only |
| `AI_FALLBACK_BASE_URL`, `AI_FALLBACK_MODEL`, `AI_FALLBACK_API_KEY` | Render secret | Optional second provider, asked when the first one fails |
| `AI_THINKING`, `AI_FALLBACK_THINKING` | optional | `off` asks the model to answer without reasoning first. Use it with Gemma on Cloudflare: about 10 times faster. Leave it empty for a host that does not know the setting |
| `AI_TIMEOUT_SECONDS` | optional | For the whole question, both providers together. Default 20 |
| `AI_DAILY_LIMIT`, `AI_DAILY_LIMIT_PER_USER` | optional | Questions that may reach a model per day (UTC), for everyone together and for one person. Defaults 40 and 10. One question takes three calls (emergency check, search, answer) and sometimes a fourth, so set the first below a quarter of the provider's daily quota |
| `AI_KILL_SWITCH` | optional | `true` stops every call to a model at once |
| `PORT` | set by Render | Defaults to 10000 |
| `FRONTEND_DIST` | Dockerfile | Where the built frontend sits in the image |
| `DEMO_MEDICINES` | Render, optional | `on` adds the invented, unverified medicines at the next start. Safe to leave on. Turning it off does not remove them. Never added beside real medicines |

Values for Gemma on Cloudflare (chosen 28 Dec): the address is
`https://api.cloudflare.com/client/v4/accounts/<ACCOUNT_ID>/ai/v1`, the model is
`@cf/google/gemma-4-26b-a4b-it`, and thinking is `off`. Put the same four values
in the `AI_FALLBACK_...` settings: about 1 call in 8 hung when tested, and the
second try answers in time (30 of 30 questions, slowest 6.3 seconds).

## Free plan behaviour
As far as I know, Render free web services stop after a period without
traffic and take a short while to start again on the next request. An uptime
ping or the paid plan avoids that (decision D1 in `handoff/STATE.md`). Check
Render's current pricing page before relying on any limit.

## Find out why something failed
Every response has an `X-Request-ID` header (browser developer tools > Network).
Search for that number in Render > service > **Logs**: each line is JSON, and
`"level": "error"` marks a failure. The line shows the kind of error and where
it happened. It never shows the error's message, addresses with ids, emails or
anything a person typed, so a log line is safe to share.

## When a deploy fails
- Logs show `Refusing to start:` with a list: set the named variables.
- Build fails at `pnpm install`: the lockfile and `frontend/package.json` are
  out of step; run `pnpm install` locally and commit `pnpm-lock.yaml`.
- `/ready` returns 503 `database unavailable`: check both Neon strings and that
  they end with `sslmode=require`.
- `/ready` returns 503 `migrations are not at head`: the migration step failed;
  read the logs above the server start.

## Roll back
Render > service > **Events** > pick the last good deploy > **Rollback**. A
migration that already ran is not undone; write a new migration to fix it.
