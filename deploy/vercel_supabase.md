# Vercel and Supabase deployment

Both Vercel projects use this repository. The frontend retains its existing public domain and OAuth callbacks. The FastAPI project connects to a dedicated Supabase Postgres database.

| Project | Root directory | Framework |
| --- | --- | --- |
| `carbon-aware-advisor` | `frontend` | Next.js |
| `carbon-aware-advisor-api` | Repository root | FastAPI |

Use the project-specific `vercel.json` in each root. The FastAPI entry point is `app.py`.

## Environment

| Project | Variable | Value |
| --- | --- | --- |
| API | `DATABASE_URL` | The Supabase session pooler URL on port 5432 with `sslmode=require` |
| API | `DATABASE_SCHEMA` | `carbon_advisor` for private checkpoint tables |
| Both | `ADVISOR_API_SECRET` | The same long randomly generated secret, stored server-side |
| Frontend | `BACKEND_API_BASE_URL` | Stable API deployment origin followed by `/api/v1` |
| Frontend | `AUTH_SECRET` or `NEXTAUTH_SECRET` | Existing Auth.js signing secret |
| Frontend | OAuth client IDs and secrets | Existing Google and GitHub credentials |

Deploy the API and check `/api/v1/health` for Postgres storage. The API waits for each decision request to reach an approval or final state. Postgres carries decision ownership and checkpoints between function invocations.

Synthetic scenarios are available by default. For live reads, set `ENABLE_LIVE_GRID_DATA=true` and `ELECTRICITYMAPS_KEY` on the API and `NEXT_PUBLIC_ENABLE_LIVE_GRID_DATA=true` on the frontend. Set `LIVE_GRID_OWNER_ID` on both projects to the same signed-in provider account ID to limit live access to that account. Redeploy both projects. Template audits are used when `OPENAI_API_KEY` is absent.

## Release checks

Run the Python tests and the frontend production build. With the API secret in the current shell, run:

```bash
bash scripts/smoke_prod.sh https://carbon-aware-advisor.vercel.app https://carbon-aware-advisor-api.vercel.app/api/v1
```

In the browser, sign in, start the routing demo, reload while approval is pending, approve the route, and download the audit CSV. For a persistence check across deployments, create the pending decision before an API redeploy and approve it after the new deployment is ready.
