# Production Scaling Narrative

This document describes how the current Carbon-Aware Compute Advisor architecture works in production today, where the current limits are, and the planned upgrade path.

## 1) Current Runtime Architecture

## 1.1 Request flow
1. The dashboard calls a same-origin Next.js route, which verifies the OAuth session and forwards the request with a server-only credential and the account identifier.
2. FastAPI authenticates the frontend and delegates execution to `WorkflowService`. Start requests run through the first approval or terminal state before returning.
3. LangGraph stores the account identifier and decision checkpoints in Postgres. Reads and changes require the owning account.
4. The sensor uses synthetic scenarios by default. When enabled, live mode reads Electricity Maps for the primary and candidate zones.
5. Policy completes a local run or waits for manager approval. Manager actions resume the same checkpoint and finalize the audit and timeline.

## 1.2 Persistence and deployment
1. Checkpoint persistence supports:
   - Async SQLite fallback for local/dev.
   - Async Postgres (`AsyncPostgresSaver`) for cloud/runtime.
2. Cloud deployment uses Vercel projects for Next.js and FastAPI, and a dedicated Supabase database for checkpoints. The database is accessed through the IPv4 session pooler.

## 1.3 Concurrency model (current)
1. API handlers are async.
2. LangGraph execution is intentionally run through sync graph calls wrapped with `asyncio.to_thread(...)`.
3. A single `asyncio.Lock()` in `WorkflowService` serializes graph access.
4. Postgres advisory locks serialize an approval across function instances. Identical retries return the saved result.

Rationale:
- This preserves interrupt/resume context correctness in the current stack.
- It avoids known runnable-context failures observed with direct async graph execution in this project.

## 1.4 Identity and route protection (frontend)
1. Frontend uses Auth.js with JWT sessions.
2. Supported providers:
   - Google
   - GitHub (optional, enabled only when provider env vars are present).
3. Middleware protects dashboard routes and redirects unauthenticated users to `/login`.
4. Decisions are bound to the signed-in provider account. The frontend server supplies the audit identity from the authenticated session.
5. Manager action UX guardrail:
   - frontend requires single-click + confirmation modal before submitting manager actions.
   - this confirmation is a UI safety control, not a backend/LangGraph workflow requirement.

## 2) Known Limits in Current Design

1. Global lock limits parallel decision throughput.
2. The dashboard polls sequentially while a decision reports processing. It can reopen a saved decision using its URL.
3. Retry/backoff is request-level only; no explicit circuit-breaker state machine yet.
4. Emissions estimates are location-based and point-in-time.
5. Each signed-in account can act on its own decisions. Delegated manager roles are deferred.

These are acceptable tradeoffs for interview demo scope and reliability.

## 3) Concurrency Upgrade Path

## 3.1 Global lock -> per-decision lock
Target:
- Replace one global lock with `dict[decision_id, asyncio.Lock]`.

Expected effect:
1. Concurrent decisions can progress independently.
2. Poll/read for one decision is not blocked by unrelated decision execution.

Implementation notes:
1. Create lock lazily per decision ID.
2. Garbage-collect old locks after terminal states.
3. Keep internal safety around shared in-memory maps (`_known_decisions`, `_in_progress`, `_errors`).

## 3.2 Optional worker model
If throughput requirements increase:
1. Keep API stateless.
2. Offload execution to queue workers.
3. Continue using Postgres checkpoints as thread state source of truth.

## 4) Transport Upgrade Path (Polling -> SSE)

Current:
- Frontend checks `GET /decisions/{id}` after a two-second delay while a decision remains in processing. A normal start request returns at the next approval or terminal state.

Target:
- Add Server-Sent Events endpoint streaming stage/status updates.

Benefits:
1. Lower poll overhead.
2. Faster UI updates.
3. Better multi-client observer behavior.

Fallback:
- Keep polling as compatibility mode when SSE is unavailable.

## 5) Reliability Upgrade Path (Circuit Breaker)

Current:
- Sensor layer has retry + exponential backoff + cache.

Target:
- Add circuit-breaker behavior for repeated dependency failures.

Policy:
1. Open breaker after repeated 429/5xx/network failures in time window.
2. Short-circuit calls while open.
3. Half-open probe after cooldown.
4. Close breaker on successful probes.

User impact:
- Health endpoint exposes dependency status.
- UI can render explicit dependency degradation states.

## 6) Carbon Accounting Roadmap

Current:
1. Location-based accounting only.
2. Point-in-time intensity estimate.

Future:
1. Time-windowed intensity integration by job duration.
2. Market-based accounting fields and disclosure.
3. Optional policy threshold for minimum routing improvement delta.

## 7) Observability and Health Semantics

Current health response includes:
1. Service status.
2. Storage mode (`sqlite` or `postgres`).
3. SQLite path (when relevant).
4. Sensor telemetry (`sensor_reachable`, `last_sensor_success_at`).

Next observability steps (deferred):
1. Structured logs with `decision_id` correlation.
2. Metrics counters for success/error/approval paths.
3. Alerting thresholds for dependency failures and workflow errors.

## 8) Why this scope is intentional

This project is optimized for interview-readiness:
1. Demonstrates real orchestration and HITL governance.
2. Uses production-grade persistence and deployment primitives.
3. Documents scaling and reliability evolution clearly.

It does not over-implement enterprise features that are not required to prove system design capability in portfolio review.
