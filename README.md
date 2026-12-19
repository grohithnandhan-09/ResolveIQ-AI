# ResolveIQ AI

> **"Support That Remembers. Intelligence That Improves."**

An enterprise-grade AI customer support platform built for **Hack With Hyderabad 4.0** (Operations & Support) powered by **Hindsight by Vectorize** for genuine persistent memory and **Groq** for ultra-fast LLM inference.

---

## Problem Statement

Customers frequently contact support teams about recurring issues and are forced to repeat their order numbers, communication preferences, technical environment, and failed troubleshooting attempts. Traditional stateless chatbots lose context the moment a session closes.

## Solution

**ResolveIQ AI** provisions an isolated **Hindsight Memory Bank** per customer (`resolveiq-cust-<customer_id>`), executing Hindsight's `retain`, `recall`, and `reflect` lifecycle alongside **Groq** (`openai/gpt-oss-120b`) so the support agent:
- Remembers prior complaints and unresolved tickets without asking the customer to repeat details.
- Captures and honors communication preferences (such as Email vs. Phone).
- Tracks whether previous solutions worked or failed, avoiding repetitive unhelpful suggestions.
- Explains transparently which retrieved memories influenced each response.

---

## Key Features

- **Genuine Hindsight by Vectorize Integration**: Uses the official `hindsight-client` Python SDK (`acreate_bank`, `aretain`, `arecall`, `areflect`, `alist_memories`, `memory.update_memory`, `memory.clear_bank_memories`). Never fakes memory via `localStorage` or static stubs.
- **Groq Context-Aware AI Chat & Tool Calling**: Real-time chat with typing indicators, timestamps, Smart Customer Context summaries, simulated order lookup tool (`lookup_simulated_order`), human handoff (`flag_human_handoff`), and inline Memory Transparency panel.
- **Alex Johnson (`CUST1001`) Live Judge Demo & Before/After Comparison**: Reproducible 5-step walkthrough (`ORD101` delay -> follow-up recall -> email preference -> unsuccessful remedy feedback -> personalized resolution) plus side-by-side **Before Memory vs. After Memory** comparison.
- **Hindsight Memory Inspector & Privacy Controls**: Inspect stored facts, test `recall` and `reflect` directly, edit/correct memories, invalidate individual memory units, or clear a customer's bank.
- **Customer Memory Timeline**: Chronological Day-by-Day view of conversations, feedback, and Hindsight operations.
- **Smart Ticket Management**: Full ticket CRUD, status/priority filtering, customer history linking, and **AI Assist with Hindsight Context**.
- **Memory Intelligence & Analytics Dashboard**: Recharts visualizations, date filters, recurring complaint detection, and clear separation between seeded demo records and live operations.
- **Role-Based Access Control (RBAC)**: JWT authentication with bcrypt password hashing for `admin`, `agent`, and `customer` roles.
- **Dark & Light Enterprise Theme**: Responsive SaaS UI built with React, TypeScript, Tailwind CSS, and Lucide icons.

---

## Technology Stack

- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide React, React Router
- **Backend**: Python 3.12, FastAPI, SQLAlchemy, Pydantic v2, SlowAPI, PyJWT/python-jose, bcrypt
- **Persistent AI Memory**: Hindsight by Vectorize (`hindsight-client`)
- **LLM Inference**: Groq API (`groq`, `openai/gpt-oss-120b`)
- **Database**: SQLite (default hackathon setup) or PostgreSQL via `DATABASE_URL`

---

## Architecture Diagram

```mermaid
flowchart LR
    UI["React + Vite Frontend"] -->|REST + JWT| API["FastAPI Backend"]
    API -->|SQLAlchemy + Alembic| DB[("PostgreSQL (Prod) / SQLite (Dev)")]
    API -->|retain / recall / reflect / list| HS["Hindsight Cloud (Per-Customer Bank)"]
    API -->|Context + Tools| GROQ["Groq LPU Inference (openai/gpt-oss-120b)"]
```

---

## Hindsight Integration Lifecycle

1. **Bank Isolation**: Each customer receives a dedicated bank (`resolveiq-cust-cust1001`), preventing cross-customer memory leakage.
2. **Recall (`arecall`)**: Before every AI reply, ResolveIQ queries the customer's bank using TEMPR retrieval (`budget="mid"`).
3. **Context Injection**: Retrieved memories (and optional `areflect` summaries) are injected into the Groq system prompt with strict instructions never to ask for already-remembered details.
4. **Retain (`aretain`)**: After each conversation turn or feedback submission (`helpful`, `not_helpful`, `issue_resolved`, `issue_not_resolved`), ResolveIQ retains the new facts and outcome into Hindsight.
5. **Privacy Controls**: Authorized agents/admins can correct (`update_memory`), invalidate (`state="invalidated"`), or clear (`clear_bank_memories`) memories.

---

## Setup & Installation

### Prerequisites
- Python 3.11+
- Node.js 20+
- A [Groq API Key](https://console.groq.com/)
- A [Hindsight Cloud API Key](https://ui.hindsight.vectorize.io/) (or local Hindsight server at `http://localhost:8888`)

### 1. Backend Setup

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` and add your credentials:

```env
GROQ_API_KEY=gsk_your_groq_key
HINDSIGHT_API_KEY=hsk_your_hindsight_key
HINDSIGHT_BASE_URL=https://api.hindsight.vectorize.io
```

Run the backend server:

```bash
uvicorn app.main:app --reload --port 8000
```

Swagger API docs are available at `http://127.0.0.1:8000/docs`.

### 2. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## Seeded Demo Roles

Seed passwords are configured via environment variables (`SEED_ADMIN_PASSWORD`, `SEED_AGENT_PASSWORD`, `SEED_CUSTOMER_PASSWORD`) before initializing an empty database.

| Role | Email | Access |
| :--- | :--- | :--- |
| **Admin** | `admin@resolveiq.ai` | Full workspace, Admin Panel, user provisioning, AI & Hindsight config |
| **Support Agent** | `agent@resolveiq.ai` | Dashboard, Chat, Tickets, Customers, Memory Inspector, Insights, Live Demo |
| **Customer (Alex)** | `alex@customer.demo` | Customer Support Chat, own Tickets, own Memory & Privacy (`CUST1001`) |

---

## Testing

### Backend Automated Tests
```bash
cd backend
.\.venv\Scripts\python.exe -m pytest app/tests/test_api.py -v
```

### Frontend Type Check & Production Build
```bash
cd frontend
npm run typecheck
npm run build
```

## Database Migrations (Alembic)

Production on Render uses **PostgreSQL** (`resolveiq-db` in `render.yaml`) and runs non-destructive migrations on startup:

```bash
cd backend
alembic upgrade head
```

Local development defaults to SQLite (`sqlite:///./resolveiq.db`). Render free web services have ephemeral local filesystems, so **never rely on SQLite for persistent production data**.

---

## Additional Documentation

- [Project Architecture](docs/ARCHITECTURE.md)
- [REST API Documentation](docs/API.md)
- [Deployment Guide (Vercel + Python Backend + Hindsight Cloud)](docs/DEPLOYMENT.md)

---

## Future Improvements

- Real-time WebSocket streaming for token-by-token Groq responses.
- Webhook listeners for external e-commerce / CRM order updates.
- Multi-language customer memory normalization.
