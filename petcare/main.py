from fastapi import FastAPI

from petcare.db import Base, engine
from petcare.medications import router as medications_router
from petcare.owners import router as owners_router

app = FastAPI(title="PetCare")
app.include_router(medications_router)
app.include_router(owners_router)

Base.metadata.create_all(bind=engine)
