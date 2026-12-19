# ResolveIQ AI — REST API Reference

Interactive Swagger documentation is automatically served by FastAPI at `/docs` and ReDoc at `/redoc`.

## Health
- `GET /api/health` — Backend liveness and database connectivity check (`200 ok` / `503 degraded`).

## Authentication (`/api/auth`)
- `POST /api/auth/register` — Public registration (creates a `customer` account only with an isolated Hindsight bank).
- `POST /api/auth/login` — Authenticate and receive a JWT bearer token.
- `GET /api/auth/me` — Retrieve the authenticated user's profile.

## Customers (`/api/customers`)
- `GET /api/customers` — List customers (supports `?search=`).
- `POST /api/customers` — Create customer and provision Hindsight bank.
- `GET /api/customers/{customer_id}` — Get customer details.
- `PATCH /api/customers/{customer_id}` — Update customer details.
- `GET /api/customers/{customer_id}/profile` — Full profile, smart context, tickets, feedback, and Hindsight memories.
- `GET /api/customers/{customer_id}/timeline` — Chronological timeline of interactions, feedback, and memory ops.

## AI Support Chat (`/api/chat`)
- `POST /api/chat/public` — Stateless guest customer support chat (no private data or Hindsight memory access).
- `GET /api/chat/conversations` — List conversations (filterable by `?customer_id=`, `?escalated_only=`). Customers see only their own.
- `GET /api/chat/conversations/{conversation_uid}` — Get conversation with messages (ownership enforced).
- `DELETE /api/chat/conversations/{conversation_uid}` — Delete conversation thread (owning customer or `admin` only; `agent` receives `403`).
- `POST /api/chat/conversations/{conversation_uid}/escalate` — Escalate thread and create/update a real support ticket (ownership enforced).
- `POST /api/chat/conversations/{conversation_uid}/agent-reply` — Human specialist reply in a customer thread (`admin`/`agent`).
- `POST /api/chat/send` — Recall Hindsight context -> Generate Groq reply -> Retain interaction.

## Hindsight Memory (`/api/memory`)
- `GET /api/memory/status` — Check cached Hindsight connectivity (60s TTL; `?refresh=true` for `admin`; secrets masked for `admin` only).
- `GET /api/memory/{customer_id}` — List stored Hindsight memories and operation logs.
- `POST /api/memory/retain` — Manually retain a structured memory unit (`admin`/`agent`).
- `POST /api/memory/recall` — Run TEMPR recall query.
- `POST /api/memory/{customer_id}/reflect` — Run Hindsight `reflect` synthesis (`admin`/`agent`).
- `PATCH /api/memory/{customer_id}/units/{memory_id}` — Edit or invalidate a memory unit (`admin`/`agent`).
- `DELETE /api/memory/{customer_id}/clear` — Clear all memories in customer bank (`admin`).

## Tickets (`/api/tickets`)
- `GET /api/tickets` — Search and filter tickets (`?status=`, `?priority=`, `?search=`).
- `POST /api/tickets` — Create ticket and retain into Hindsight.
- `PATCH /api/tickets/{ticket_id}` — Update status, assignee, or resolution notes.
- `POST /api/tickets/{ticket_id}/ai-assist` — Generate Hindsight-backed resolution draft.

## Feedback (`/api/feedback`)
- `GET /api/feedback` — List feedback records.
- `POST /api/feedback` — Record feedback and retain outcome in Hindsight.

## Analytics & Insights (`/api/analytics`)
- `GET /api/analytics/dashboard?days=30` — KPIs, trends, and demo/live breakdown.
- `GET /api/analytics/insights` — Memory Intelligence insights.

## Demo Walkthrough (`/api/demo`)
- `GET /api/demo/scenario` — Retrieve the 5-step `CUST1001` scenario.
- `POST /api/demo/run-step` — Execute a live step for `CUST1001`.
- `POST /api/demo/compare` — Side-by-side Before Memory vs. After Memory comparison.
- `POST /api/demo/reset/{customer_id}` — Clear customer's live memory bank for re-demo.

## Admin (`/api/admin`)
- `GET /api/admin/users` — List users (`admin`).
- `PATCH /api/admin/users/{user_id}` — Update user role or active state (`admin`).
- `GET /api/admin/config` — View AI & Hindsight config (secrets masked).
- `PATCH /api/admin/config` — Update AI config or runtime API keys (`admin`).
- `POST /api/admin/test-connections` — Live connectivity test for Hindsight & Groq.
