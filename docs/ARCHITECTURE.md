# ResolveIQ AI — Architecture & Design

## Overview

ResolveIQ AI separates presentation, business orchestration, relational state, and persistent AI memory:

1. **Frontend (`frontend/`)**: Single-page React + TypeScript application styled with Tailwind CSS (`dark` and `light` modes). Communicates exclusively with the FastAPI backend via `src/services/api.ts`. Never holds secret API keys.
2. **Backend API (`backend/app/routes/`)**: FastAPI routers enforcing Pydantic validation, JWT authentication, and role-based permissions (`admin`, `agent`, `customer`).
3. **Services (`backend/app/services/`)**:
   - `hindsight_service.py`: Official `hindsight-client` wrapper managing per-customer memory banks (`resolveiq-cust-<id>`), `acreate_bank`, `aretain`, `arecall`, `areflect`, `alist_memories`, `memory.update_memory`, and `memory.clear_bank_memories`.
   - `llm_service.py`: Official `groq` `AsyncGroq` wrapper with context-aware system prompting and tool calling (`lookup_simulated_order`, `flag_human_handoff`).
   - `memory_service.py`: Coordinates Hindsight calls, logs every operation honestly to `MemoryActivityLog`, and builds transparent memory explanations.
   - `ticket_service.py`: Ticket ID generation and Hindsight-assisted resolution drafting.
   - `seed_service.py`: Deterministic initial demo data clearly tagged with `is_demo_seeded=True`.
4. **Relational Database (`backend/app/models/entities.py`)**: SQLAlchemy models (`User`, `Customer`, `Conversation`, `Message`, `Ticket`, `Feedback`, `MemoryActivityLog`, `SystemSetting`).

## How AI Improvement Works Without Claiming Model Retraining

ResolveIQ AI does **not** retrain LLM weights. Instead, it achieves measurable improvement over time through Hindsight's persistent memory loop:
- Customer feedback (`helpful`, `not_helpful`, `issue_resolved`, `issue_not_resolved`) is stored in the relational database (PostgreSQL in production, SQLite in local dev) and retained in Hindsight (`retain_feedback_memory`).
- Subsequent `arecall` and `areflect` calls retrieve both prior complaints and solution outcomes, enabling Groq to avoid previously failed troubleshooting steps and personalize replies to stored preferences.
