# Carbon-Aware Compute Advisor

An agent that chooses where a heavy computing job should run. If the local power grid is over its
carbon limit, it finds a cleaner region in the Nordics and asks a manager before moving the job.

**[Try the steps](https://tejaswath.github.io/#carbon)** (no sign-in) · **[Open the app](https://carbon-aware-advisor.vercel.app)** (Google or GitHub sign-in) · [Run it](#run-it)

[![Tests](https://github.com/Tejaswath/carbon-aware-advisor/actions/workflows/ci.yml/badge.svg)](https://github.com/Tejaswath/carbon-aware-advisor/actions/workflows/ci.yml)

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Tejaswath/carbon-aware-advisor/main/docs/how-it-works-dark.webp">
  <img src="https://raw.githubusercontent.com/Tejaswath/carbon-aware-advisor/main/docs/how-it-works-light.webp" width="820" alt="The agent’s steps: read the local grid, compare other regions, apply the limit. Within the limit the job runs here. Over it, a manager is asked to run it here, move it or postpone it. Then the agent works out the CO₂ and writes the report. In the example Stockholm is at 75 g of CO₂ per kWh, the limit is 40 g and Luleå is at 25 g, so the agent asks to move the job there.">
</picture>

1. **Read the grid.** How many grams of CO₂ each kWh causes in your region right now.
2. **Compare regions.** Look for the cleanest one that is within the limit: four areas in Sweden, one in Norway, and Finland.
3. **Apply the limit.** Within the limit, the job runs at home. Over it, the agent stops and waits.
4. **Ask a manager.** Move the job, run it at home anyway, or postpone it. Moving is only offered when a cleaner region was found.
5. **Report.** Estimated CO₂, who decided what and when, and a CSV to download.

A decision that waits for a manager is saved in the database, so it survives a restart.

## Good to know

- By default the grid numbers come from made-up scenarios, so every path can be tried. Live numbers from
  [Electricity Maps](https://www.electricitymaps.com/) can be switched on for one account.
- It doesn't start real jobs. It records the decision and what it would have saved.
- CO₂ is an estimate: energy times the grid's intensity at that moment (location-based accounting).
- With an OpenAI key, a model writes the short explanation in the report. Without one, it uses a template.

## Built with

| Part | Tools |
| --- | --- |
| Agent | Python, LangGraph |
| API | FastAPI |
| Web app | Next.js, TypeScript, Tailwind CSS, Auth.js |
| Data | PostgreSQL on Supabase, or SQLite on your own computer |
| Hosting | Vercel |

## Run it

You need Python 3.12 and Node 24.

```bash
# API, from the root of the repo
cp .env.example .env
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn backend.app.main:app --reload --port 8000
```

```bash
# Web app, in a second terminal
cd frontend
cp .env.example .env.local
npm ci
npm run dev                      # http://localhost:3000
```

Put the same `ADVISOR_API_SECRET` in both env files, and add a Google or GitHub OAuth app for the
sign-in. Leave `DATABASE_URL` empty to use SQLite.

## Tests

```bash
python -m pytest -q              # 45 tests: agent, policy, API, sensor and report
```

## More

[Architecture](ARCHITECTURE.md) · [Deploying to Vercel and Supabase](deploy/vercel_supabase.md)
