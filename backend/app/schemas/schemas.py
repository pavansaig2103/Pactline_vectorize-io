from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime
from typing import Optional

class ORM(BaseModel):
    model_config=ConfigDict(from_attributes=True)

class ClientCreate(BaseModel):
    name:str=Field(min_length=1,max_length=200)
    company:str=Field(min_length=1,max_length=200)
    industry:str=""
    email:str=""
    phone:str=""
    account_owner:str=""
    relationship_status:str="Active"
    communication_preferences:str=""

class ClientUpdate(BaseModel):
    name:Optional[str]=None; company:Optional[str]=None; industry:Optional[str]=None
    email:Optional[str]=None; phone:Optional[str]=None; account_owner:Optional[str]=None
    relationship_status:Optional[str]=None; communication_preferences:Optional[str]=None

class ClientOut(ORM):
    id:str; name:str; company:str; industry:str; email:str; phone:str
    account_owner:str; relationship_status:str; communication_preferences:str
    created_at:datetime; updated_at:datetime

class InteractionCreate(BaseModel):
    client_id:str
    type:str
    title:str=""
    content:str=Field(min_length=1)
    participants:str=""
    occurred_at:Optional[datetime]=None
    idempotency_key:Optional[str]=None

class CommitmentOut(ORM):
    id:str; client_id:str; interaction_id:str; title:str; description:str
    responsible_person:str; deadline:Optional[datetime]; priority:str; status:str
    created_at:datetime; updated_at:datetime

class CommitmentUpdate(BaseModel):
    status:str

class AgentAsk(BaseModel):
    client_id:str
    question:str=Field(min_length=1)
