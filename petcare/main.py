from fastapi import FastAPI

from petcare.appointments import router as appointments_router
from petcare.db import Base, engine
from petcare.health import router as health_router
from petcare.medications import router as medications_router
from petcare.owners import router as owners_router
from petcare.pets import router as pets_router

app = FastAPI(title="PetCare")
app.include_router(health_router)
app.include_router(appointments_router)
app.include_router(medications_router)
app.include_router(owners_router)
app.include_router(pets_router)

Base.metadata.create_all(bind=engine)
