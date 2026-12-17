# PACTLINE

PACTLINE is a dark-first client memory and commitment intelligence platform. It combines durable application records with official Hindsight Cloud memory and Groq structured extraction.

## Architecture

```mermaid
flowchart LR
  UI[Next.js UI] --> API[FastAPI]
  API --> DB[(SQLite / SQLAlchemy)]
  API --> Groq[Groq structured extraction]
  API --> Hindsight[Hindsight Cloud SDK]
  Hindsight --> Bank[(Tenant-safe client memory bank)]
```

## Requirements

- Python 3.10+
- Node.js 20+
- Groq API key for extraction and answers
- Hindsight Cloud API key and base URL for memory operations

## Install

```powershell
python -m pip install -r backend/requirements.txt
npm install
npm install --prefix frontend
Copy-Item .env.example .env
```

## Run

```powershell
npm run dev
```

Frontend: http://localhost:3000
Backend: http://localhost:8000
API docs: http://localhost:8000/docs

## Northstar Logistics demo

Configure `HINDSIGHT_API_KEY` and, for AI answers, `GROQ_API_KEY` before seeding. The seed command is intentionally strict: if Hindsight credentials are missing or a retain operation fails, it exits with an error and prints the exact failure.

```powershell
npm run seed
```

Seed five additional, repeatable client examples with two interactions and two structured commitments each:

```powershell
npm run seed:portfolio
```

On first run this creates/reuses Northstar Logistics, seeds five chronological November 2026 interactions, creates the three structured commitments, creates/reuses the deterministic Hindsight bank, and retains each interaction through the official SDK. Rerunning the command reuses SQLite records and skips already-successful retain operations.

Reset and recreate the complete demo without stale interaction or memory duplication:

```powershell
npm run seed:reset
```

Reset deletes the Northstar SQLite records and its Hindsight bank, then recreates the demo. This is destructive only for the demo tenant's Northstar records. Verify actual recall and reflect through the Memory Explorer or API after seeding.

## Environment

See `.env.example`. Never expose API keys through `NEXT_PUBLIC_*` variables.

## Memory workflow

1. An interaction is saved to SQLite.
2. Groq extracts facts, commitments and blockers with JSON validation.
3. PACTLINE derives a stable bank ID from tenant and client UUIDs.
4. Hindsight `create_bank` is used only when the bank is absent.
5. Hindsight `retain` stores the interaction context and extracted content.
6. Recall uses Hindsight `recall`; reflect uses Hindsight `reflect`.
7. Operational commitments remain authoritative in SQLAlchemy records.

Hindsight SDK: `hindsight-client==1.3.2`.

## Important behavior

- Missing API credentials return explicit configuration or network failures.
- The UI never invents successful Hindsight operations.
- Commitment completion is always a manual status action.
- Cross-tenant client access is filtered by the fixed demo tenant in all relevant routes.

## Test

```powershell
npm run test
npm run build
```

## Deployment

- Deploy the frontend to Vercel.
- Deploy the backend to Render using `python -m uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`.
- Set SQLite to a persistent volume or replace with a managed database before production.
- Configure the Hindsight and Groq environment variables in the backend only.
