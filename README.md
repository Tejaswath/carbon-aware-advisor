# Carbon-Aware Compute Advisor

> Evaluate where to run a compute workload using grid carbon intensity, a policy threshold, and human approval.

**Live app →** [carbon-aware-advisor.vercel.app](https://carbon-aware-advisor.vercel.app)

---

### What This Project Does

- Evaluates clearly labeled synthetic scenarios and can use live Nordic grid intensity from [Electricity Maps](https://www.electricitymaps.com/) when enabled.
- Evaluates whether to run locally, route to a cleaner zone, or require manager approval.
- Simulates the workload decision and records policy, estimated emissions, approvals, and a CSV audit.

### Why It Matters

Teams can reduce Scope 2 emissions from compute jobs without losing governance controls.

### How It Works

1. User enters workload energy (kWh), threshold, and primary zone.
2. Backend fetches primary and candidate zone intensities.
3. Policy decides: `run_now_local` · `route_to_clean_region` · `require_manager_decision`
4. If approval is needed, the workflow pauses until manager action, then resumes and finalizes audit output.

### Stack

- **Frontend:** Next.js · TypeScript · Tailwind · Auth.js (Google / GitHub sign-in)
- **Backend:** FastAPI · LangGraph · Python
- **Data:** Electricity Maps API · PostgreSQL (prod) · SQLite (local fallback)
- **Deploy:** Vercel (Next.js and FastAPI) · Supabase Postgres. See [deployment setup](deploy/vercel_supabase.md).

### Quick Local Run

```bash
# Run from this repository's root. Copy .env.example to .env first.
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.app.main:app --reload --port 8000

# In a new terminal, copy frontend/.env.example to frontend/.env.local.
cd frontend
npm ci
npm run dev
```

Use the same nonempty `ADVISOR_API_SECRET` in both local env files. Configure a Google or GitHub OAuth app with a localhost callback and open `http://localhost:3000`. Keep `DATABASE_URL` empty to use SQLite.

### Demo Scenarios

- **Grid Clean** → local execution completes directly
- **Route Available** → approval, then routed execution with savings
- **Needs Approval** → postpone or override path

Demo scenarios use synthetic intensity profiles to provide predictable policy paths when live conditions do not trigger every branch.

### Notes

- Accounting shown is location-based.
- Point-in-time intensity is used for estimates; real emissions vary with job duration.
- Carbon intensity data sourced from [Electricity Maps](https://www.electricitymaps.com/).
