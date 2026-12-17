import sys
sys.path.insert(0,'backend')
from app.database import SessionLocal, Base, engine
from app.config import settings
from app.models.models import Tenant, Client, Interaction
from app.main import process_interaction

Base.metadata.create_all(bind=engine)
db=SessionLocal()
tenant=db.get(Tenant,settings.DEMO_TENANT_ID)
if not tenant:
    tenant=Tenant(id=settings.DEMO_TENANT_ID,name='Pactline Demo Workspace'); db.add(tenant); db.commit()
existing=db.query(Client).filter(Client.tenant_id==tenant.id,Client.company=='Northstar Logistics').first()
if existing:
    print('Demo data already exists. Delete pactline.db to reseed.')
    raise SystemExit(0)
client=Client(tenant_id=tenant.id,name='Northstar Logistics',company='Northstar Logistics',industry='Logistics and Transportation',email='ops@northstar.example',phone='+1 555 014 800',account_owner='Aisha Rahman',relationship_status='Active',communication_preferences='Weekly progress email; monthly executive review')
db.add(client); db.commit(); db.refresh(client)
texts=[
('Meeting','Delivery tracking integration commitment','We need the delivery tracking integration completed before our next quarterly review.'),
('Email','Security documentation blocker','Our security team needs the documentation before approving the integration.'),
('Support conversation','Recurring documentation blocker','We still have not received the security documentation. This is delaying our internal approval.'),
('Project update','Operations review request','Our operations director wants a progress update before the next review.'),
('Meeting','Delivery delay concern','We are concerned about the delay and need a clear action plan.')]
for kind,title,content in texts:
    i=Interaction(tenant_id=tenant.id,client_id=client.id,type=kind,title=title,content=content,participants='Client stakeholder team',processing_status='queued',retention_status='pending')
    db.add(i); db.commit(); db.refresh(i); process_interaction(db,i,client)
print(f'Seeded Northstar Logistics and {len(texts)} interactions')
