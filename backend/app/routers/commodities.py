from typing import Any, Dict
from fastapi import APIRouter
from app.services.commodity_service import outlook_all

router = APIRouter(prefix="/commodities", tags=["Commodity Outlook"])

@router.get("/outlook")
def commodity_outlook() -> Dict[str, Any]:
    return outlook_all()
