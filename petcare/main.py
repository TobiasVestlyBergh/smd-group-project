from fastapi import FastAPI

from petcare.database import Base, engine
from petcare.medications import router as medications_router

app = FastAPI(title="PetCare")
app.include_router(medications_router)

Base.metadata.create_all(bind=engine)
