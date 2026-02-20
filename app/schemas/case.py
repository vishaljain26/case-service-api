from pydantic import BaseModel, Field
from typing import Any, Dict
from datetime import datetime

class CaseCreate(BaseModel):
    reference_number: str = Field(min_length=1, max_length=100)
    payload: Dict[str, Any]

class CaseRead(BaseModel):
    id: int
    reference_number: str
    payload: Dict[str, Any]
    status: str
    created_at: datetime
    updated_at: datetime | None = None

    class Config:
        from_attributes = True