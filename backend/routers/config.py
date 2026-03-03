from fastapi import APIRouter
import os

router = APIRouter(prefix="/config", tags=["config"])

@router.get("/clinic-mode")
def clinic_mode():
    mode = os.getenv("CLINIC_MODE", "single")
    return {"clinic_mode": mode}

