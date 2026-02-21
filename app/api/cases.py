from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.deps import get_db
from app.schemas.case import CaseCreate, CaseRead
from app.services import case_service

router = APIRouter(prefix="/cases", tags=["cases"])

@router.post("",response_model=CaseRead, status_code=201)
def create_case(payload: CaseCreate, db: Session = Depends(get_db)):
    try:
        obj = case_service.create_case(db, payload)
        return obj
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/{case_id}", response_model=CaseRead)
def read_case(case_id: int, db: Session = Depends(get_db)):
    try:
        obj = case_service.get_case_or_404(db, case_id)
        return obj
    except case_service.CaseNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))