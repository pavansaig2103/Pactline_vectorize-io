# Architecture

- Next.js App Router frontend
- FastAPI backend
- SQLAlchemy SQLite persistence
- Groq for extraction and grounded answer generation
- Hindsight Cloud for long-term client context

The SQLite database is authoritative for clients, interactions, commitments and audit records. Hindsight is authoritative for long-term semantic memory and transparent recall/reflect evidence.
