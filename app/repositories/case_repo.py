from sqlalchemy.orm import Session

from app.models.case import Case
from app.schemas.case import CaseCreate

def create_case(db: Session, data: CaseCreate) -> Case:
    obj = Case(
        reference_number=data.reference_number,
        payload=data.payload,
        status='pending'
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj

def get_case(db: Session, case_id: int) -> Case | None:
    return db.get(Case,case_id)