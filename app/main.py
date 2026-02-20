from fastapi import FastAPI
from sqlalchemy import text
from app.db.session import engine
from app.models.base import Base
from app.models.case import Case

app = FastAPI(title="Case Processing Service", version="1.0.0")

@app.get("/health")
def health_check():    
    return {"status": "ok"}


@app.get("/db-health")
def db_health_check():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"db_status": "ok"}
    
@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)
