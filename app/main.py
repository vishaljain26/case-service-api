from fastapi import FastAPI
from sqlalchemy import text
from app.db.session import engine
from app.models.base import Base
from app.models.case import Case
from app.api.cases import router as cases_router

app = FastAPI(title="Case Processing Service", version="1.0.0")
@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)

app.include_router(cases_router)

@app.get("/health")
def health_check():    
    return {"status": "ok"}


@app.get("/db-health")
def db_health_check():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"db_status": "ok"}
    

