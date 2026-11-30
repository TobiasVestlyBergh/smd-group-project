from fastapi import FastAPI

from petcare.db import Base, engine
from petcare.health import router as health_router
from petcare.medications import router as medications_router

app = FastAPI(title="PetCare")
app.include_router(health_router)
app.include_router(medications_router)

Base.metadata.create_all(bind=engine)
