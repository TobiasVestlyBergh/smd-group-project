import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from petcare.appointments import router as appointments_router
from petcare.db import Base, engine
from petcare.health import router as health_router
from petcare.medications import router as medications_router
from petcare.owners import router as owners_router
from petcare.pets import router as pets_router

app = FastAPI(title="PetCare")


CORS_ORIGINS = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5500,http://127.0.0.1:5500,"
    "http://localhost:8080,http://127.0.0.1:8080",
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type"],
)


app.include_router(health_router)
app.include_router(appointments_router)
app.include_router(medications_router)
app.include_router(owners_router)
app.include_router(pets_router)

Base.metadata.create_all(bind=engine)
