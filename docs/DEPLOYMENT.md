# Deployment and hosting continuity

## Current services

| Component | Location |
| --- | --- |
| Frontend | [Vercel production](https://twiggy-genie-khaki.vercel.app) |
| API and MCP | [Railway API](https://twiggy-api-production.up.railway.app/health), `/mcp` |
| Database | Neon PostgreSQL, Singapore; private connection URI |
| Repository | [Twiggy-Genie](https://github.com/Itzmemanish01/Twiggy-Genie) |

Railway service `twiggy-api` uses the repository-root Dockerfile in the `production` environment. Vercel's project root is `frontend/`. The current workflow deploys with provider CLIs; a GitHub push alone is not a release. Phase 4 changes documentation and a verification script, so the running application does not require redeployment for these changes.

## Configuration

| Setting | Where | Meaning |
| --- | --- | --- |
| `DATABASE_URL` | Backend secret | Target Neon/PostgreSQL URI, including provider-required TLS settings |
| `GEMINI_API_KEY` | Backend secret | Model access; absent key enables the deterministic fallback |
| `GEMINI_MODEL` | Backend | Model identifier; default documented in README |
| `FRONTEND_ORIGIN` | Backend | `https://twiggy-genie-khaki.vercel.app` |
| `MCP_PUBLIC_HOST` | Backend | `twiggy-api-production.up.railway.app`, without scheme/path |
| `PORT` | Railway | Assigned by Railway; Docker binds `0.0.0.0` |
| `MCP_URL` | Backend, optional | Explicit override; production normally uses loopback on `PORT` |
| `VITE_API_URL` | Vercel build | `https://twiggy-api-production.up.railway.app` |

Only public values belong in `VITE_*` variables. Never commit `.env`, bearer tokens or service credentials. The Docker image excludes the supplied raw dataset and evaluation cases. Inspect `.dockerignore` before changing packaging.

## Prepare a release

Use an isolated test database first. Install the pinned Python requirements and frontend lockfile dependencies, run migrations and seed the supplied catalogue, then run the backend tests and frontend build as described in README. `LOCAL_EXPIRY_TEST=1` requires the test API and test process to use the same database.

For a production schema change, back up or create a recoverable Neon branch before migration. Set `DATABASE_URL` securely in the current shell to the intended target, then run from the repository root:

```powershell
backend/.venv/Scripts/python.exe backend/scripts/migrate.py
if ($LASTEXITCODE -ne 0) { throw "Migration failed; stop release" }
```

The migration runner executes the sorted SQL files transactionally; it does not maintain an Alembic version table. Migrations are written to be repeatable. Confirm the new migration is compatible with the running version before applying it. `006_high_value_approval.sql` is required for the current checkout implementation. Docker startup does not run migrations automatically.

For a new database only, place the organizer-provided files in `data/raw/` and validate/import them:

```powershell
backend/.venv/Scripts/python.exe backend/scripts/seed.py --check
if ($LASTEXITCODE -ne 0) { throw "Dataset validation failed" }
backend/.venv/Scripts/python.exe backend/scripts/seed.py
if ($LASTEXITCODE -ne 0) { throw "Dataset import failed" }
```

Seed operations upsert supplied IDs. Do not re-seed a live catalogue casually: updated data can invalidate carts. Reset the shell's database override afterward so local tests cannot accidentally target production.

## Publish application changes

Log into the intended Railway and Vercel accounts. In a linked checkout, check `railway status` and `vercel project inspect` before release. Commit only when the owner requests it. CLI deployment can publish an uncommitted checkout, so record the source revision and any reviewed local differences.

From the repository root, with the CLIs on PATH:

```powershell
railway up --service twiggy-api --environment production
if ($LASTEXITCODE -ne 0) { throw "Backend deployment failed" }
vercel deploy --cwd frontend --prod
if ($LASTEXITCODE -ne 0) { throw "Frontend deployment failed" }
```

In this workstation the provider executables are also available as `backend/.venv/deployment-tools/node_modules/.bin/railway.cmd` and `vercel.cmd`. Prefer a clean reviewed checkout/archive when deploying; inspect upload exclusions and omit local environments, dependencies, private data and unrelated editor files.

Wait for the backend rollout to become active and inspect failed build/runtime logs before proceeding. Update `VITE_API_URL` at build time if the API domain changes. Changing it after a build does not rewrite the bundle.

## Verify a release

1. Load the public frontend and its JavaScript/CSS assets; check browser console and API requests.
2. Check `/health`, then run [the SDK/Inspector verifier](MCP_CLIENTS.md). Health alone does not query the database.
3. Run the external MCP ordering regression: fresh user, constraints, preview, approval, replay rejection, cancellation and ownership.
4. Manually exercise guest/registered flows, preferences, chat, ordinary and high-value approvals, My Orders and a narrow viewport before final submission.
5. Record deployed version, test counts, time and known failures. Do not report a test that was not run.

For rollback, select a previously successful Railway deployment and Vercel production deployment using their dashboards/CLIs. Check database compatibility before rolling back application code. Never drop customer data or reverse a migration without a reviewed recovery plan. A frontend rollback may still call the currently deployed API.

## Hosting through 31 January 2027

**Owner-managed, as requested on 24 December 2026.** The application must remain available through 31 January 2027. Phase 4's read-only Railway check found a trial, 28 trial days remaining, USD 5 credit balance, no subscription and an `INACTIVE` subscription state, while the service itself was online. The trial therefore does not cover the complete required period (approximately 21 January expiry; confirm the exact date in the dashboard). Low current usage is not evidence of future coverage.

The owner will handle Railway billing/plan continuity. No paid plan, payment method, spending limit or deployment setting was changed. Before the trial expires, confirm a plan/credit arrangement that covers the required date and review usage limits. Check Neon and Vercel account quotas as well, and keep the Gemini key/quota active for model-assisted chat. Re-run health and authenticated MCP checks after any hosting change. Future availability is not guaranteed by a successful check today.

Provider references: [Railway plans](https://docs.railway.com/pricing/plans), [project usage](https://docs.railway.com/projects/project-usage), [CLI usage checks](https://docs.railway.com/cli/usage).
