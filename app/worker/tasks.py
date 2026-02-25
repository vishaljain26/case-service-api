import time
from sqlalchemy.orm import Session

from app.worker.celery_app import celery_app
from app.db.session import SessionLocal
from app.services.case_service import mark_processing, mark_completed, mark_failed


@celery_app.task(name="process_case")
def process_case(case_id: int) -> None:
    db: Session = SessionLocal()
    try:
        #Move to Processing
        mark_processing(db, case_id)

        # Simulate Work
        time.sleep(5)

        #Move to Completed
        mark_completed(db, case_id)
    except Exception as e:
        #Best effort to mark failed, but we don't want to lose the exception
        try:
            mark_failed(db, case_id, reason=str(e))
        except Exception:
            pass
        raise e
    finally:
        db.close()