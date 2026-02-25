from sqlalchemy.orm import Session

from app.models.case import Case
from app.repositories import case_repo
from app.schemas import case
from app.schemas.case import CaseCreate

class CaseNotFoundError(Exception):
    pass

class InvalidStateTransitionError(Exception):
    pass

def create_case(db: Session, data: CaseCreate) -> Case:
    return case_repo.create_case(db, data)

def get_case_or_404(db: Session, case_id: int) -> Case:
    obj = case_repo.get_case(db, case_id)
    if not obj:
        raise CaseNotFoundError(f"Case with id {case_id} not found")
    return obj

def mark_processing(db: Session, case_id: int) -> Case:
    obj = get_case_or_404(db, case_id)
    if obj.status != "pending":
        raise InvalidStateTransitionError(f"Cannot process from status={obj.status}")
    obj.status = "processing"
    db.commit()
    db.refresh(obj)
    return obj

def mark_completed(db: Session, case_id: int) -> Case:
    obj = get_case_or_404(db, case_id)
    if obj.status != "processing":
        raise InvalidStateTransitionError(f"Cannot complete from status={obj.status}")
    obj.status = "completed"
    db.commit()
    db.refresh(obj)
    return obj

def mark_failed(db: Session, case_id: int, reason: str | None = None) -> Case:
    obj = get_case_or_404(db, case_id)
    # Allow FAIL from any non-completed state for now
    if obj.status == "completed":
        raise InvalidStateTransitionError("Cannot fail a completed case")
    obj.status = "failed"
    db.commit()
    db.refresh(obj)
    return obj