from datetime import datetime, timezone, timedelta
from typing import Optional
import json, hashlib
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import or_, func
from .database import Base, engine, get_db
from .config import settings
from .models.models import Tenant, Client, Interaction, Commitment, MemoryOperation, AIInsight, AuditLog
from .schemas.schemas import ClientCreate, ClientUpdate, InteractionCreate, AgentAsk, CommitmentUpdate
from .services.groq_service import GroqService
from .services.hindsight_service import HindsightService

Base.metadata.create_all(bind=engine)
app=FastAPI(title="PACTLINE API",version="1.0.0")
app.add_middleware(CORSMiddleware,allow_origins=["http://localhost:3000","http://127.0.0.1:3000"],allow_credentials=True,allow_methods=["*"],allow_headers=["*"])
groq=GroqService(); hindsight=HindsightService()
TENANT=settings.DEMO_TENANT_ID

def tenant(db):
    t=db.get(Tenant,TENANT)
    if not t:
        t=Tenant(id=TENANT,name="Pactline Demo Workspace"); db.add(t); db.commit()
    return t

def bank_id(client:Client):
    raw=f"{TENANT}:{client.id}".encode()
    return "pactline_"+hashlib.sha256(raw).hexdigest()[:24]

def model_dict(obj):
    if obj is None: return None
    if isinstance(obj,(list,tuple)): return [model_dict(item) for item in obj]
    if hasattr(obj,"model_dump"): return obj.model_dump(mode="json")
    if hasattr(obj,"dict"): return obj.dict()
    if hasattr(obj,"__dict__"):
        return {k:v for k,v in vars(obj).items() if not k.startswith("_") and not hasattr(v,"__call")}
    return obj if isinstance(obj,(dict,str,int,float,bool,type(None))) else str(obj)

def client_row(c):
    return {k:getattr(c,k) for k in ["id","name","company","industry","email","phone","account_owner","relationship_status","communication_preferences","created_at","updated_at"]}

@app.exception_handler(Exception)
async def safe_error(request, exc):
    return {"detail":"An unexpected server error occurred. Please retry."}

@app.get("/health")
def health(db:Session=Depends(get_db)): return {"status":"ok","database":"connected"}
@app.get("/api/health/ai")
def ai_health(): return {"configured":bool(settings.GROQ_API_KEY),"status":"configured" if settings.GROQ_API_KEY else "not_configured"}
@app.get("/api/health/hindsight")
def hs_health(): return hindsight.health()

@app.get("/api/clients")
def clients(search:Optional[str]=None, status:Optional[str]=None, limit:int=Query(50,le=200),offset:int=0,db:Session=Depends(get_db)):
    tenant(db); q=db.query(Client).filter(Client.tenant_id==TENANT)
    if search:
        s=f"%{search}%"; q=q.filter(or_(Client.name.ilike(s),Client.company.ilike(s),Client.industry.ilike(s)))
    if status: q=q.filter(Client.relationship_status==status)
    total=q.count(); rows=q.order_by(Client.created_at.desc()).offset(offset).limit(limit).all()
    return {"items":[client_row(c) for c in rows],"total":total}

@app.post("/api/clients",status_code=201)
def create_client(data:ClientCreate,db:Session=Depends(get_db)):
    tenant(db)
    c=Client(tenant_id=TENANT,**data.model_dump()); db.add(c); db.commit(); db.refresh(c)
    return client_row(c)

@app.get("/api/clients/{client_id}")
def get_client(client_id:str,db:Session=Depends(get_db)):
    c=db.query(Client).filter(Client.id==client_id,Client.tenant_id==TENANT).first()
    if not c: raise HTTPException(404,"Client not found")
    return client_row(c)

@app.patch("/api/clients/{client_id}")
def update_client(client_id:str,data:ClientUpdate,db:Session=Depends(get_db)):
    c=db.query(Client).filter(Client.id==client_id,Client.tenant_id==TENANT).first()
    if not c: raise HTTPException(404,"Client not found")
    for k,v in data.model_dump(exclude_unset=True).items(): setattr(c,k,v)
    db.commit(); db.refresh(c); return client_row(c)

@app.delete("/api/clients/{client_id}",status_code=204)
def delete_client(client_id:str,db:Session=Depends(get_db)):
    c=db.query(Client).filter(Client.id==client_id,Client.tenant_id==TENANT).first()
    if not c: raise HTTPException(404,"Client not found")
    db.delete(c); db.commit(); return None

@app.post("/api/interactions",status_code=201)
def add_interaction(data:InteractionCreate,db:Session=Depends(get_db)):
    tenant(db)
    c=db.query(Client).filter(Client.id==data.client_id,Client.tenant_id==TENANT).first()
    if not c: raise HTTPException(404,"Client not found")
    if data.idempotency_key:
        existing=db.query(Interaction).filter(Interaction.idempotency_key==data.idempotency_key,Interaction.tenant_id==TENANT).first()
        if existing: return {"id":existing.id,"duplicate":True,"processing_status":existing.processing_status,"retention_status":existing.retention_status}
    i=Interaction(tenant_id=TENANT,client_id=c.id,type=data.type,title=data.title,content=data.content,participants=data.participants,occurred_at=data.occurred_at or datetime.now(timezone.utc),idempotency_key=data.idempotency_key)
    db.add(i); db.commit(); db.refresh(i)
    process_interaction(db,i,c)
    db.refresh(i)
    return {"id":i.id,"duplicate":False,"processing_status":i.processing_status,"retention_status":i.retention_status,"processing_error":i.processing_error}

def process_interaction(db:Session,i:Interaction,c:Client):
    i.processing_status="processing"; db.commit()
    try:
        extracted=groq.extract(i.content)
        bank=bank_id(c)
        hindsight.ensure_bank(bank,c.company or c.name)
        retain_content=f"Client: {c.name} ({c.company}). Interaction ({i.type}, {i.occurred_at.isoformat()}): {i.content}\nExtracted facts: {json.dumps(extracted.get('facts',[]))}\nBlockers: {json.dumps(extracted.get('blockers',[]))}\nConcerns: {json.dumps(extracted.get('concerns',[]))}"
        result=hindsight.retain(bank,retain_content,i.occurred_at,i.id)
        i.retention_status="retained"; i.processing_status="completed"
        evidence=json.dumps(model_dict(result),ensure_ascii=False)
        op=MemoryOperation(tenant_id=TENANT,client_id=c.id,interaction_id=i.id,operation="retain",bank_id=bank,status="success",evidence=evidence)
        db.add(op)
        for item in extracted.get("commitments",[]):
            if not isinstance(item,dict) or not item.get("title"):
                continue
            if db.query(Commitment).filter(Commitment.interaction_id==i.id,Commitment.title==item["title"]).first(): continue
            deadline=None
            if isinstance(item.get("deadline"),str):
                try: deadline=datetime.fromisoformat(item["deadline"].replace("Z","+00:00"))
                except Exception: deadline=None
            db.add(Commitment(tenant_id=TENANT,client_id=c.id,interaction_id=i.id,title=item["title"][:300],description=item.get("description",""),responsible_person=item.get("responsible_person","")[:200],deadline=deadline,priority=item.get("priority","Medium") if item.get("priority") in ["Low","Medium","High","Critical"] else "Medium",status="Pending"))
        db.commit()
    except Exception as exc:
        i.processing_status="failed"; i.retention_status="failed"; i.processing_error=str(exc)
        op=MemoryOperation(tenant_id=TENANT,client_id=c.id,interaction_id=i.id,operation="retain",bank_id=bank_id(c),status="failed",error=str(exc)); db.add(op); db.commit()

@app.get("/api/clients/{client_id}/history")
def history(client_id:str,limit:int=Query(50,le=200),offset:int=0,db:Session=Depends(get_db)):
    c=db.query(Client).filter(Client.id==client_id,Client.tenant_id==TENANT).first()
    if not c: raise HTTPException(404,"Client not found")
    q=db.query(Interaction).filter(Interaction.client_id==client_id,Interaction.tenant_id==TENANT)
    total=q.count(); rows=q.order_by(Interaction.occurred_at.desc()).offset(offset).limit(limit).all()
    return {"items":[{"id":r.id,"type":r.type,"title":r.title,"content":r.content,"participants":r.participants,"occurred_at":r.occurred_at,"processing_status":r.processing_status,"retention_status":r.retention_status,"processing_error":r.processing_error} for r in rows],"total":total}

@app.get("/api/interactions/{interaction_id}")
def get_interaction(interaction_id:str,db:Session=Depends(get_db)):
    r=db.query(Interaction).filter(Interaction.id==interaction_id,Interaction.tenant_id==TENANT).first()
    if not r: raise HTTPException(404,"Interaction not found")
    return {"id":r.id,"client_id":r.client_id,"type":r.type,"title":r.title,"content":r.content,"participants":r.participants,"occurred_at":r.occurred_at,"processing_status":r.processing_status,"retention_status":r.retention_status,"processing_error":r.processing_error}

@app.get("/api/clients/{client_id}/commitments")
def client_commitments(client_id:str,db:Session=Depends(get_db)):
    rows=db.query(Commitment).filter(Commitment.client_id==client_id,Commitment.tenant_id==TENANT).order_by(Commitment.created_at.desc()).all(); return {"items":[{k:getattr(r,k) for k in ["id","client_id","interaction_id","title","description","responsible_person","deadline","priority","status","created_at","updated_at"]} for r in rows]}

@app.get("/api/commitments")
def commitments(status:Optional[str]=None,limit:int=Query(100,le=300),offset:int=0,db:Session=Depends(get_db)):
    q=db.query(Commitment).filter(Commitment.tenant_id==TENANT)
    if status: q=q.filter(Commitment.status==status)
    total=q.count(); rows=q.order_by(Commitment.created_at.desc()).offset(offset).limit(limit).all()
    return {"items":[{k:getattr(r,k) for k in ["id","client_id","interaction_id","title","description","responsible_person","deadline","priority","status","created_at","updated_at"]} for r in rows],"total":total}

@app.patch("/api/commitments/{commitment_id}")
def update_commitment(commitment_id:str,data:CommitmentUpdate,db:Session=Depends(get_db)):
    if data.status not in ["Pending","In progress","Completed","Blocked","Overdue","At Risk"]: raise HTTPException(422,"Invalid commitment status")
    r=db.query(Commitment).filter(Commitment.id==commitment_id,Commitment.tenant_id==TENANT).first()
    if not r: raise HTTPException(404,"Commitment not found")
    old=r.status; r.status=data.status; db.add(AuditLog(tenant_id=TENANT,entity_type="commitment",entity_id=r.id,action="status_changed",details=json.dumps({"from":old,"to":data.status}))); db.commit(); db.refresh(r)
    return {k:getattr(r,k) for k in ["id","client_id","interaction_id","title","description","responsible_person","deadline","priority","status","created_at","updated_at"]}

@app.get("/api/clients/{client_id}/memories")
def memories(client_id:str,db:Session=Depends(get_db)):
    c=db.query(Client).filter(Client.id==client_id,Client.tenant_id==TENANT).first()
    if not c: raise HTTPException(404,"Client not found")
    rows=db.query(MemoryOperation).filter(MemoryOperation.client_id==client_id,MemoryOperation.tenant_id==TENANT).order_by(MemoryOperation.created_at.desc()).all()
    return {"bank_id":bank_id(c),"items":[{"id":r.id,"operation":r.operation,"bank_id":r.bank_id,"status":r.status,"query":r.query,"evidence":r.evidence,"conclusion":r.conclusion,"error":r.error,"interaction_id":r.interaction_id,"created_at":r.created_at} for r in rows]}

@app.post("/api/clients/{client_id}/memory/retain")
def retain(client_id:str,payload:dict,db:Session=Depends(get_db)):
    c=db.query(Client).filter(Client.id==client_id,Client.tenant_id==TENANT).first()
    if not c: raise HTTPException(404,"Client not found")
    content=payload.get("content","").strip()
    if not content: raise HTTPException(422,"Content is required")
    op=MemoryOperation(tenant_id=TENANT,client_id=c.id,operation="retain",bank_id=bank_id(c),status="pending")
    db.add(op); db.commit()
    try:
        hindsight.ensure_bank(bank_id(c),c.company or c.name)
        result=hindsight.retain(bank_id(c),content,None,None)
        op.status="success"; op.evidence=json.dumps(model_dict(result),ensure_ascii=False); db.commit()
        return {"status":"success","bank_id":bank_id(c),"results":model_dict(result)}
    except Exception as exc:
        op.status="failed"; op.error=str(exc); db.commit(); raise HTTPException(502,"Hindsight retain failed. No result was fabricated.")

@app.post("/api/clients/{client_id}/memory/recall")
def recall(client_id:str,payload:dict,db:Session=Depends(get_db)):
    c=db.query(Client).filter(Client.id==client_id,Client.tenant_id==TENANT).first()
    if not c: raise HTTPException(404,"Client not found")
    query=payload.get("query","").strip()
    if not query: raise HTTPException(422,"Query is required")
    op=MemoryOperation(tenant_id=TENANT,client_id=c.id,operation="recall",bank_id=bank_id(c),status="pending",query=query)
    db.add(op); db.commit()
    try:
        result=hindsight.recall(bank_id(c),query); op.status="success"; op.evidence=json.dumps(model_dict(result),ensure_ascii=False); db.commit()
        return {"status":"success","bank_id":bank_id(c),"results":model_dict(result)}
    except Exception as exc:
        op.status="failed"; op.error=str(exc); db.commit(); raise HTTPException(502,"Hindsight recall failed. No result was fabricated.")

@app.post("/api/clients/{client_id}/memory/reflect")
def reflect(client_id:str,payload:dict,db:Session=Depends(get_db)):
    c=db.query(Client).filter(Client.id==client_id,Client.tenant_id==TENANT).first()
    if not c: raise HTTPException(404,"Client not found")
    query=payload.get("query","").strip()
    if not query: raise HTTPException(422,"Query is required")
    op=MemoryOperation(tenant_id=TENANT,client_id=c.id,operation="reflect",bank_id=bank_id(c),status="pending",query=query); db.add(op); db.commit()
    try:
        result=hindsight.reflect(bank_id(c),query); op.status="success"; op.conclusion=json.dumps(model_dict(result),ensure_ascii=False); db.commit()
        return {"status":"success","bank_id":bank_id(c),"results":model_dict(result)}
    except Exception as exc:
        op.status="failed"; op.error=str(exc); db.commit(); raise HTTPException(502,"Hindsight reflect failed. No result was fabricated.")

@app.post("/api/agent/ask")
def agent_ask(payload:AgentAsk,db:Session=Depends(get_db)):
    c=db.query(Client).filter(Client.id==payload.client_id,Client.tenant_id==TENANT).first()
    if not c: raise HTTPException(404,"Client not found")
    commitments=db.query(Commitment).filter(Commitment.client_id==c.id,Commitment.tenant_id==TENANT).all()
    cm=json.dumps([{k:getattr(r,k) for k in ["title","description","responsible_person","deadline","priority","status"]} for r in commitments],default=str)
    evidence="No Hindsight context available."
    try:
        recalled=hindsight.recall(bank_id(c),payload.question); evidence=json.dumps(model_dict(recalled),ensure_ascii=False)
    except Exception as exc:
        evidence=f"Hindsight recall unavailable: {exc}"
    answer=groq.answer(payload.question,evidence,cm)
    op=MemoryOperation(tenant_id=TENANT,client_id=c.id,operation="recall",bank_id=bank_id(c),status="success" if "unavailable" not in evidence.lower() else "failed",query=payload.question,evidence=evidence,conclusion=answer); db.add(op); db.commit()
    return {"answer":answer,"verified_commitments":model_dict(commitments),"retrieved_evidence":model_dict(recalled) if 'recalled' in locals() else None,"bank_id":bank_id(c)}

@app.post("/api/agent/brief")
def agent_brief(payload:dict,db:Session=Depends(get_db)):
    payload["question"]="Prepare a meeting brief with verified facts, retrieved evidence, risks, and recommended next actions." if not payload.get("question") else payload["question"]
    return agent_ask(AgentAsk(client_id=payload["client_id"],question=payload["question"]),db)

@app.get("/api/dashboard/stats")
def dashboard_stats(db:Session=Depends(get_db)):
    tenant(db); now=datetime.now(timezone.utc)
    total=db.query(Client).filter(Client.tenant_id==TENANT).count(); active=db.query(Client).filter(Client.tenant_id==TENANT,Client.relationship_status=="Active").count()
    pending=db.query(Commitment).filter(Commitment.tenant_id==TENANT,Commitment.status.in_(["Pending","In progress","Blocked","At Risk"])).count()
    overdue=db.query(Commitment).filter(Commitment.tenant_id==TENANT,Commitment.status=="Overdue").count()
    blockers=db.query(Commitment).filter(Commitment.tenant_id==TENANT,Commitment.status=="Blocked").count()
    return {"total_clients":total,"active_clients":active,"pending_commitments":pending,"overdue_commitments":overdue,"unresolved_blockers":blockers}

@app.get("/api/dashboard/activity")
def dashboard_activity(db:Session=Depends(get_db)):
    interactions=db.query(Interaction).filter(Interaction.tenant_id==TENANT).order_by(Interaction.occurred_at.desc()).limit(8).all()
    insights=db.query(AIInsight).filter(AIInsight.tenant_id==TENANT).order_by(AIInsight.created_at.desc()).limit(5).all()
    return {"interactions":[{"id":r.id,"client_id":r.client_id,"type":r.type,"title":r.title or r.content[:80],"occurred_at":r.occurred_at,"status":r.processing_status} for r in interactions],"insights":[{"id":r.id,"title":r.title,"content":r.content,"created_at":r.created_at} for r in insights]}

@app.get("/api/dashboard/risks")
def dashboard_risks(db:Session=Depends(get_db)):
    rows=db.query(Commitment).filter(Commitment.tenant_id==TENANT,Commitment.status.in_(["Blocked","Overdue","Pending","At Risk"])).order_by(Commitment.updated_at.desc()).limit(10).all()
    result=[]
    for r in rows:
        evidence=f"Verified commitment '{r.title}' has status {r.status}."
        risk="High" if r.status in ("Overdue","Blocked","At Risk") else "Medium"
        result.append({"client_id":r.client_id,"title":r.title,"risk":risk,"evidence":evidence,"status":r.status,"recommendation":"Assign an owner and next action" if r.responsible_person else "Confirm ownership and next action"})
    return {"items":result}
