from sqlalchemy.orm import Session

from app.models.case import Case
from app.repositories import case_repo
from app.schemas import case
from app.schemas.case import CaseCreate

class CaseNotFoundError(Exception):
    pass

def create_case(db: Session, data: CaseCreate) -> Case:
    return case_repo.create_case(db, data)

def get_case_or_404(db: Session, case_id: int) -> Case:
    obj = case_repo.get_case(db, case_id)
    if not obj:
        raise CaseNotFoundError(f"Case with id {case_id} not found")
    return obj