"""Seed five additional, repeatable demo accounts with real Hindsight retains.

Run from the repository root with: python -m backend.app.seed_portfolio
The fixture is idempotent and never resets existing client state.
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime

from .config import settings
from .database import Base, SessionLocal, engine
from .models.models import Client, Commitment, Interaction, MemoryOperation, Tenant
from .services.hindsight_service import HindsightService

TENANT_ID = settings.DEMO_TENANT_ID

PORTFOLIO = [
    {
        "slug": "cedar-health",
        "client": {"name": "Cedar Health Network", "company": "Cedar Health Network", "industry": "Healthcare", "email": "operations@cedar-health.example", "account_owner": "Maya Chen", "relationship_status": "At Risk", "communication_preferences": "Weekly implementation updates; include security and operations leads."},
        "interactions": [
            {"date": "2026-12-02T14:00:00+00:00", "type": "Meeting", "title": "Patient intake integration scope", "content": "Cedar Health wants the patient intake integration ready for a January pilot. Their operations team needs a test workflow before staff training begins.", "participants": "Cedar operations lead; Pactline implementation team"},
            {"date": "2026-12-09T14:00:00+00:00", "type": "Project update", "title": "Security review waiting on data map", "content": "The security review cannot finish until Pactline sends the data flow map. Cedar can provide test records after the map is approved.", "participants": "Cedar security lead; Maya Chen"},
        ],
        "commitments": [
            {"title": "Send patient data flow map", "description": "Provide the data flow map required for Cedar's security review.", "owner": "Pactline security lead", "deadline": "2026-12-19T23:59:00+00:00", "priority": "High", "status": "Blocked", "source": 1},
            {"title": "Prepare January pilot workflow", "description": "Prepare a patient intake test workflow before staff training.", "owner": "Pactline implementation team", "deadline": "2027-01-08T23:59:00+00:00", "priority": "High", "status": "Pending", "source": 0},
        ],
    },
    {
        "slug": "meridian-retail",
        "client": {"name": "Meridian Retail Group", "company": "Meridian Retail Group", "industry": "Retail", "email": "digital@meridian-retail.example", "account_owner": "Noah Patel", "relationship_status": "Active", "communication_preferences": "Concise fortnightly email summaries; share launch risks early."},
        "interactions": [
            {"date": "2026-12-03T16:00:00+00:00", "type": "Email", "title": "Loyalty analytics pilot confirmed", "content": "Meridian confirmed a loyalty analytics pilot across three stores. The merchandising team will provide the initial product catalogue.", "participants": "Meridian digital team; Noah Patel"},
            {"date": "2026-12-11T16:00:00+00:00", "type": "Meeting", "title": "Catalogue mapping underway", "content": "The catalogue import is in progress. Meridian asked for a sample dashboard before approving the wider rollout, and the pilot date remains January 15.", "participants": "Meridian merchandising director; Pactline product lead"},
        ],
        "commitments": [
            {"title": "Deliver sample loyalty dashboard", "description": "Share the sample dashboard for the three-store pilot review.", "owner": "Pactline product lead", "deadline": "2027-01-08T23:59:00+00:00", "priority": "High", "status": "In progress", "source": 1},
            {"title": "Complete catalogue mapping", "description": "Map Meridian's initial product catalogue into the pilot schema.", "owner": "Pactline data team", "deadline": "2027-01-05T23:59:00+00:00", "priority": "Medium", "status": "Pending", "source": 0},
        ],
    },
    {
        "slug": "atlas-manufacturing",
        "client": {"name": "Atlas Manufacturing", "company": "Atlas Manufacturing", "industry": "Manufacturing", "email": "systems@atlas-manufacturing.example", "account_owner": "Elena Brooks", "relationship_status": "At Risk", "communication_preferences": "Weekly technical checkpoint with the plant IT owner."},
        "interactions": [
            {"date": "2026-12-01T10:30:00+00:00", "type": "Support conversation", "title": "ERP connector blocked by network allowlist", "content": "Atlas's plant network is rejecting the ERP connector. Their IT team needs the outbound IP range before they can update the allowlist.", "participants": "Atlas plant IT; Pactline support"},
            {"date": "2026-12-12T10:30:00+00:00", "type": "Project update", "title": "Test connection still pending", "content": "The connector package is ready, but Atlas has not confirmed the allowlist change. The planned December 20 validation is at risk.", "participants": "Atlas plant IT; Elena Brooks"},
        ],
        "commitments": [
            {"title": "Provide connector IP range", "description": "Send the outbound IP range for Atlas's network allowlist.", "owner": "Pactline infrastructure team", "deadline": "2026-12-16T23:59:00+00:00", "priority": "Critical", "status": "Completed", "source": 0},
            {"title": "Validate ERP connector", "description": "Complete the plant test connection after Atlas confirms its allowlist update.", "owner": "Atlas plant IT", "deadline": "2026-12-20T23:59:00+00:00", "priority": "High", "status": "At Risk", "source": 1},
        ],
    },
    {
        "slug": "bluehaven-energy",
        "client": {"name": "Bluehaven Energy", "company": "Bluehaven Energy", "industry": "Energy", "email": "gridops@bluehaven-energy.example", "account_owner": "Sam Rivera", "relationship_status": "Active", "communication_preferences": "Monthly steering meeting and written change log for scope decisions."},
        "interactions": [
            {"date": "2026-12-04T13:00:00+00:00", "type": "Meeting", "title": "Grid monitoring pilot kickoff", "content": "Bluehaven approved a grid monitoring pilot for two substations. The first milestone is a telemetry schema agreed by both engineering teams.", "participants": "Bluehaven grid operations; Pactline engineering"},
            {"date": "2026-12-13T13:00:00+00:00", "type": "Email", "title": "Telemetry schema approved", "content": "Bluehaven approved the telemetry schema. The remaining dependency is a deployment window from the control room team.", "participants": "Bluehaven control room; Sam Rivera"},
        ],
        "commitments": [
            {"title": "Publish monitoring runbook", "description": "Write the operations runbook for the two-substation pilot.", "owner": "Pactline engineering", "deadline": "2026-12-22T23:59:00+00:00", "priority": "Medium", "status": "In progress", "source": 0},
            {"title": "Confirm control room deployment window", "description": "Agree a deployment window with Bluehaven control room operations.", "owner": "Bluehaven control room", "deadline": None, "priority": "High", "status": "Pending", "source": 1},
        ],
    },
    {
        "slug": "pinecrest-financial",
        "client": {"name": "Pinecrest Financial", "company": "Pinecrest Financial", "industry": "Financial Services", "email": "technology@pinecrest-financial.example", "account_owner": "Jordan Lee", "relationship_status": "Onboarding", "communication_preferences": "Send a short Friday summary and escalate compliance questions promptly."},
        "interactions": [
            {"date": "2026-12-05T15:30:00+00:00", "type": "Meeting", "title": "Portfolio reporting onboarding", "content": "Pinecrest began onboarding for portfolio reporting. Compliance asked for a field-level data dictionary before approving the sample export.", "participants": "Pinecrest compliance; Jordan Lee"},
            {"date": "2026-12-15T15:30:00+00:00", "type": "Project update", "title": "Sample export review scheduled", "content": "Pinecrest scheduled the sample export review for December 22. The data dictionary has been delivered and compliance is reviewing it.", "participants": "Pinecrest technology lead; Pactline data team"},
        ],
        "commitments": [
            {"title": "Complete field-level data dictionary", "description": "Document the fields included in the portfolio reporting export.", "owner": "Pactline data team", "deadline": "2026-12-12T23:59:00+00:00", "priority": "High", "status": "Completed", "source": 0},
            {"title": "Attend sample export review", "description": "Review the sample portfolio export with Pinecrest compliance.", "owner": "Pactline account team", "deadline": "2026-12-22T23:59:00+00:00", "priority": "High", "status": "Pending", "source": 1},
        ],
    },
]


def bank_id(client: Client) -> str:
    raw = f"{TENANT_ID}:{client.id}".encode()
    return "pactline_" + hashlib.sha256(raw).hexdigest()[:24]


def seed_portfolio() -> int:
    if not settings.HINDSIGHT_API_KEY:
        print("ERROR: HINDSIGHT_API_KEY is not configured; no portfolio fixtures were seeded.", file=sys.stderr)
        return 1
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    hindsight = HindsightService()
    retained_new = 0
    failures: list[str] = []
    try:
        tenant = db.get(Tenant, TENANT_ID)
        if not tenant:
            db.add(Tenant(id=TENANT_ID, name="Pactline Demo Workspace"))
            db.commit()

        for account in PORTFOLIO:
            spec = account["client"]
            client = db.query(Client).filter(
                Client.tenant_id == TENANT_ID,
                Client.company == spec["company"],
                Client.name == spec["name"],
            ).first()
            if not client:
                client = Client(tenant_id=TENANT_ID, **spec)
                db.add(client)
                db.commit()
                db.refresh(client)

            bank = bank_id(client)
            try:
                hindsight.ensure_bank(bank, client.company)
            except Exception as exc:
                failures.append(f"{client.name} bank: {exc}")

            interactions: list[Interaction] = []
            for index, item in enumerate(account["interactions"]):
                key = f"portfolio-v1-{account['slug']}-{item['date'][:10]}"
                interaction = db.query(Interaction).filter(
                    Interaction.tenant_id == TENANT_ID,
                    Interaction.idempotency_key == key,
                ).first()
                if not interaction:
                    interaction = Interaction(
                        tenant_id=TENANT_ID,
                        client_id=client.id,
                        idempotency_key=key,
                        occurred_at=datetime.fromisoformat(item["date"]),
                        type=item["type"],
                        title=item["title"],
                        content=item["content"],
                        participants=item["participants"],
                        processing_status="queued",
                        retention_status="pending",
                    )
                    db.add(interaction)
                    db.commit()
                    db.refresh(interaction)
                interactions.append(interaction)

                retained = db.query(MemoryOperation).filter(
                    MemoryOperation.tenant_id == TENANT_ID,
                    MemoryOperation.interaction_id == interaction.id,
                    MemoryOperation.operation == "retain",
                    MemoryOperation.status == "success",
                ).first()
                if retained:
                    continue
                body = (
                    f"Client: {client.name} ({client.company}). "
                    f"Interaction ({item['type']}, {item['date']}): {item['content']}"
                )
                try:
                    result = hindsight.retain(bank, body, datetime.fromisoformat(item["date"]), key)
                    interaction.processing_status = "completed"
                    interaction.retention_status = "retained"
                    interaction.processing_error = ""
                    db.add(MemoryOperation(
                        tenant_id=TENANT_ID,
                        client_id=client.id,
                        interaction_id=interaction.id,
                        operation="retain",
                        bank_id=bank,
                        status="success",
                        evidence=json.dumps(result, default=str, ensure_ascii=False),
                    ))
                    db.commit()
                    retained_new += 1
                except Exception as exc:
                    interaction.processing_status = "failed"
                    interaction.retention_status = "failed"
                    interaction.processing_error = str(exc)
                    db.add(MemoryOperation(
                        tenant_id=TENANT_ID,
                        client_id=client.id,
                        interaction_id=interaction.id,
                        operation="retain",
                        bank_id=bank,
                        status="failed",
                        error=str(exc),
                    ))
                    db.commit()
                    failures.append(f"{client.name} retain {key}: {exc}")

            for item in account["commitments"]:
                existing = db.query(Commitment).filter(
                    Commitment.tenant_id == TENANT_ID,
                    Commitment.client_id == client.id,
                    Commitment.title == item["title"],
                ).first()
                if existing:
                    continue
                deadline = datetime.fromisoformat(item["deadline"]) if item["deadline"] else None
                db.add(Commitment(
                    tenant_id=TENANT_ID,
                    client_id=client.id,
                    interaction_id=interactions[item["source"]].id,
                    title=item["title"],
                    description=item["description"],
                    responsible_person=item["owner"],
                    deadline=deadline,
                    priority=item["priority"],
                    status=item["status"],
                ))
            db.commit()

        clients = db.query(Client).filter(Client.tenant_id == TENANT_ID).count()
        interactions = db.query(Interaction).filter(Interaction.tenant_id == TENANT_ID).count()
        commitments = db.query(Commitment).filter(Commitment.tenant_id == TENANT_ID).count()
        print(f"Portfolio seed complete: {clients} clients, {interactions} interactions, {commitments} commitments total; {retained_new} new Hindsight retains.")
        if failures:
            print(f"Completed with {len(failures)} memory failure(s):", file=sys.stderr)
            for failure in failures:
                print(f"- {failure}", file=sys.stderr)
            return 1
        return 0
    finally:
        db.close()
        if hindsight.client:
            hindsight.client.close()


if __name__ == "__main__":
    raise SystemExit(seed_portfolio())
