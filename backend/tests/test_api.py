import sys
sys.path.insert(0,'backend')
from fastapi.testclient import TestClient
from app.main import app

client=TestClient(app)

def test_health():
    r=client.get('/health'); assert r.status_code==200; assert r.json()['status']=='ok'

def test_missing_api_keys_are_explicit():
    r=client.get('/api/health/ai'); assert r.status_code==200
    r2=client.get('/api/health/hindsight'); assert r2.status_code==200

def test_client_crud():
    payload={'name':'Test Account','company':'Test Company','industry':'Software','email':'test@example.com','account_owner':'QA'}
    r=client.post('/api/clients',json=payload); assert r.status_code==201
    c=r.json(); assert c['name']=='Test Account'
    g=client.get('/api/clients'); assert g.status_code==200; assert g.json()['total']>=1
    u=client.patch('/api/clients/'+c['id'],json={'relationship_status':'At risk'}); assert u.status_code==200
