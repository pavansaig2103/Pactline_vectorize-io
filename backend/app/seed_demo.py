from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

# Support both `python -m app.seed_demo` from backend/ and `python -m backend.app.seed_demo` from repo root.
if __package__ in (None, ""):
    backend_dir = str(Path(__file__).resolve().parents[1])
    if backend_dir not in sys.path:
        sys.path.insert(0, backend_dir)

try:
    from .config import settings
    from .database import Base, SessionLocal, engine
    from .models.models import Tenant, Client, Interaction, Commitment, MemoryOperation, AuditLog
    from .services.hindsight_service import HindsightService
except ImportError:
    from app.config import settings
    from app.database import Base, SessionLocal, engine
    from app.models.models import Tenant, Client, Interaction, Commitment, MemoryOperation, AuditLog
    from app.services.hindsight_service import HindsightService

TENANT_ID = settings.DEMO_TENANT_ID

INTERACTIONS = [
    {
        "key": "northstar-2026-11-03",
        "occurred": "2026-11-03T15:00:00+00:00",
        "type": "Meeting",
        "title": "Delivery tracking API integration requested",
        "content": "Northstar Logistics needs a delivery tracking API integration completed before the next quarterly review. Operations currently updates tracking manually.",
        "participants": "Northstar operations team; Pactline account team",
    },
    {
        "key": "northstar-2026-11-06",
        "occurred": "2026-11-06T15:00:00+00:00",
        "type": "Email",
        "title": "Pilot delivery commitment",
        "content": "Pactline's account manager committed to delivering a working API integration pilot by November 20, 2026.",
        "participants": "Northstar operations director; Pactline account manager",
    },
    {
        "key": "northstar-2026-11-10",
        "occurred": "2026-11-10T15:00:00+00:00",
        "type": "Meeting",
        "title": "Security approval documentation requirement",
        "content": "Northstar's security team requires data handling and API security documentation before approving the integration.",
        "participants": "Northstar security team; Pactline technical lead",
    },
    {
        "key": "northstar-2026-11-14",
        "occurred": "2026-11-14T15:00:00+00:00",
        "type": "Project update",
        "title": "Integration progressing; approval pending",
        "content": "Pactline confirmed integration work is progressing, but security documentation approval is still pending.",
        "participants": "Pactline account manager; Northstar operations director",
    },
    {
        "key": "northstar-2026-11-18",
        "occurred": "2026-11-18T15:00:00+00:00",
        "type": "Support conversation",
        "title": "Security documents have not arrived",
        "content": "Northstar followed up to state that the security documents have not been received. The security team cannot approve the integration without them.",
        "participants": "Northstar operations director; Pactline support",
    },
]


def bank_id(client: Client) -> str:
    import hashlib
    return "pactline_" + hashlib.sha256(f"{TENANT_ID}:{client.id}".encode()).hexdigest()[:24]


def reset_demo(db) -> None:
    client = db.query(Client).filter(Client.tenant_id == TENANT_ID, Client.name == "Northstar Logistics").first()
    if client:
        bank = bank_id(client)
        hs = HindsightService()
        if not hs.client:
            raise RuntimeError("HINDSIGHT_API_KEY is not configured; reset cannot safely remove the demo memory bank")
        try:
            hs.client.delete_bank(bank)
            print(f"Reset Hindsight bank: {bank}")
        except Exception as exc:
            # Deletion can return a not-found response for an already-reset demo. Other failures are explicit.
            message = str(exc).lower()
            if "404" not in message and "not found" not in message:
                raise RuntimeError(f"Failed to reset Hindsight bank {bank}: {exc}")

        db.query(MemoryOperation).filter(MemoryOperation.client_id == client.id).delete(synchronize_session=False)
        db.query(Commitment).filter(Commitment.client_id == client.id).delete(synchronize_session=False)
        db.query(Interaction).filter(Interaction.client_id == client.id).delete(synchronize_session=False)
        db.delete(client)
        db.commit()
        print("Reset SQLite Northstar records")


def seed_demo(reset: bool = False) -> int:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    retained = 0
    failures: list[str] = []
    hs = None

    if not settings.HINDSIGHT_API_KEY:
        print("ERROR: HINDSIGHT_API_KEY is not configured.", file=sys.stderr)
        print("No demo Hindsight memory was ingested.", file=sys.stderr)
        return 1

    try:
        tenant = db.get(Tenant, TENANT_ID)
        if not tenant:
            tenant = Tenant(id=TENANT_ID, name="Pactline Demo Workspace")
            db.add(tenant)
            db.commit()

        if reset:
            reset_demo(db)

        client = db.query(Client).filter(
            Client.tenant_id == TENANT_ID,
            Client.name == "Northstar Logistics",
            Client.company == "Northstar Logistics",
        ).first()
        if not client:
            client = Client(
                tenant_id=TENANT_ID,
                name="Northstar Logistics",
                company="Northstar Logistics",
                industry="Logistics",
                email="ops@northstar.example",
                phone="",
                account_owner="Aisha Rahman",
                relationship_status="At Risk",
                communication_preferences="Enterprise client implementing a delivery tracking API. Prefer weekly progress updates and monthly executive review.",
            )
            db.add(client)
            db.commit()
            db.refresh(client)
            print("Created client: Northstar Logistics")
        else:
            client.industry = "Logistics"
            client.account_owner = "Aisha Rahman"
            client.relationship_status = "At Risk"
            client.communication_preferences = "Enterprise client implementing a delivery tracking API. Prefer weekly progress updates and monthly executive review."
            db.commit()
            print("Reused client: Northstar Logistics")

        bank = bank_id(client)
        hs = HindsightService()
        try:
            bank_result = hs.ensure_bank(bank, "Northstar Logistics")
            print(f"Hindsight bank ready: {bank} ({'created' if bank_result['created'] else 'reused'})")
        except Exception as exc:
            print(f"ERROR: Hindsight bank operation failed: {exc}", file=sys.stderr)
            return 1

        interactions: list[Interaction] = []
        for item in INTERACTIONS:
            interaction = db.query(Interaction).filter(
                Interaction.tenant_id == TENANT_ID,
                Interaction.idempotency_key == item["key"],
            ).first()
            occurred = datetime.fromisoformat(item["occurred"])
            if not interaction:
                interaction = Interaction(
                    tenant_id=TENANT_ID,
                    client_id=client.id,
                    type=item["type"],
                    title=item["title"],
                    content=item["content"],
                    participants=item["participants"],
                    occurred_at=occurred,
                    processing_status="completed",
                    retention_status="pending",
                    idempotency_key=item["key"],
                )
                db.add(interaction)
                db.commit()
                db.refresh(interaction)
                print(f"Created interaction: {item['occurred'][:10]} — {item['title']}")
            else:
                interactions.append(interaction)

            existing_success = db.query(MemoryOperation).filter(
                MemoryOperation.tenant_id == TENANT_ID,
                MemoryOperation.client_id == client.id,
                MemoryOperation.interaction_id == interaction.id,
                MemoryOperation.operation == "retain",
                MemoryOperation.status == "success",
            ).first()
            if existing_success:
                print(f"Reused retained memory: {item['key']}")
                continue

            retain_content = (
                f"Client: Northstar Logistics (Logistics). "
                f"Interaction date: {item['occurred']}. "
                f"Type: {item['type']}. Title: {item['title']}. "
                f"Chronological evidence: {item['content']}"
            )
            try:
                result = hs.retain(
                    bank,
                    retain_content,
                    timestamp=occurred,
                    document_id=item["key"],
                )
                interaction.retention_status = "retained"
                interaction.processing_status = "completed"
                interaction.processing_error = ""
                operation = MemoryOperation(
                    tenant_id=TENANT_ID,
                    client_id=client.id,
                    interaction_id=interaction.id,
                    operation="retain",
                    bank_id=bank,
                    status="success",
                    evidence=json.dumps(json.loads(json.dumps(result, default=str)), ensure_ascii=False),
                )
                db.add(operation)
                db.commit()
                retained += 1
                print(f"Retained memory: {item['key']}")
            except Exception as exc:
                interaction.retention_status = "failed"
                interaction.processing_status = "failed"
                interaction.processing_error = str(exc)
                operation = MemoryOperation(
                    tenant_id=TENANT_ID,
                    client_id=client.id,
                    interaction_id=interaction.id,
                    operation="retain",
                    bank_id=bank,
                    status="failed",
                    error=str(exc),
                )
                db.add(operation)
                db.commit()
                failures.append(f"{item['key']}: {exc}")
                print(f"ERROR: Retain failed for {item['key']}: {exc}", file=sys.stderr)

        if retained == 0:
            print("Retain summary: no new memories; existing successful retain operations were reused")
        else:
            print(f"Retain summary: {retained} interaction(s) retained")

        source_by_key = {i.idempotency_key: i for i in db.query(Interaction).filter(Interaction.client_id == client.id).all()}
        commitment_specs = [
            {
                "title": "API integration pilot",
                "description": "Deliver a working delivery tracking API integration pilot.",
                "responsible": "Pactline account manager",
                "deadline": datetime(2026, 11, 20, 23, 59, 0, tzinfo=timezone.utc),
                "priority": "High",
                "status": "Blocked",
                "source_key": "northstar-2026-11-06",
            },
            {
                "title": "Security documentation",
                "description": "Provide data handling and API security documentation for Northstar's approval process.",
                "responsible": "Pactline technical lead",
                "deadline": None,
                "priority": "High",
                "status": "Pending",
                "source_key": "northstar-2026-11-10",
            },
            {
                "title": "Quarterly review preparation",
                "description": "Prepare the Northstar quarterly review update. The preparation is dependent on completing the API integration pilot.",
                "responsible": "Pactline account team",
                "deadline": None,
                "priority": "High",
                "status": "At Risk",
                "source_key": "northstar-2026-11-03",
            },
        ]

        commitments_created = 0
        for spec in commitment_specs:
            existing = db.query(Commitment).filter(
                Commitment.tenant_id == TENANT_ID,
                Commitment.client_id == client.id,
                Commitment.title == spec["title"],
            ).first()
            source = source_by_key.get(spec["source_key"])
            if existing:
                existing.description = spec["description"]
                existing.responsible_person = spec["responsible"]
                existing.deadline = spec["deadline"]
                existing.priority = spec["priority"]
                existing.status = spec["status"]
                db.commit()
                print(f"Reused commitment: {spec['title']} ({spec['status']})")
            else:
                if not source:
                    failures.append(f"Missing source interaction for commitment: {spec['title']}")
                    continue
                db.add(Commitment(
                    tenant_id=TENANT_ID,
                    client_id=client.id,
                    interaction_id=source.id,
                    title=spec["title"],
                    description=spec["description"],
                    responsible_person=spec["responsible"],
                    deadline=spec["deadline"],
                    priority=spec["priority"],
                    status=spec["status"],
                ))
                db.commit()
                commitments_created += 1
                print(f"Created commitment: {spec['title']} ({spec['status']})")

        print(f"SQLite summary: 1 client, 5 interactions, 3 commitments ({commitments_created} new)")
        if failures:
            print(f"ERROR: Demo seed completed with {len(failures)} failure(s)", file=sys.stderr)
            for failure in failures:
                print(f"- {failure}", file=sys.stderr)
            return 1
        print("SUCCESS: Northstar demo data and actual Hindsight memory operations are ready")
        return 0
    finally:
        db.close()
        if hs and hs.client:
            hs.client.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed or reset the Northstar Logistics PACTLINE demo")
    parser.add_argument("--reset", action="store_true", help="Delete and recreate the Northstar demo client, SQLite records, and Hindsight bank")
    args = parser.parse_args()
    raise SystemExit(seed_demo(reset=args.reset))


if __name__ == "__main__":
    main()
