import os
from celery import Celery
from dotenv import load_dotenv

load_dotenv()

CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL")
CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND")

if not CELERY_BROKER_URL:
    raise ValueError("CELERY_BROKER_URL is not set")

celery_app = Celery("case_service", broker=CELERY_BROKER_URL, backend=CELERY_RESULT_BACKEND)

def _env_bool(name: str, default: str = "0") -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "y", "on"}

celery_app.conf.task_always_eager = _env_bool("CELERY_TASK_ALWAYS_EAGER", "0")
celery_app.conf.task_eager_propagates = True

celery_app.autodiscover_tasks(["app.worker"])

