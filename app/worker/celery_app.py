import os
from celery import Celery
from dotenv import load_dotenv

load_dotenv()

CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL")
CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND")

if not CELERY_BROKER_URL:
    raise ValueError("CELERY_BROKER_URL is not set")

celery_app = Celery("case_service", broker=CELERY_BROKER_URL, backend=CELERY_RESULT_BACKEND)

celery_app.autodiscover_tasks(["app.worker"])

