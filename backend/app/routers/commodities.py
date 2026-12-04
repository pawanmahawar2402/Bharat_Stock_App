from typing import Any, Dict
from fastapi import APIRouter
from app.services.commodity_service import outlook_all, find_commodity

router = APIRouter(prefix="/commodities", tags=["Commodity Outlook"])

@router.get("/outlook")
def commodity_outlook() -> Dict[str, Any]:
    return outlook_all()


@router.get("/search")
def commodity_search(q: str = "") -> Dict[str, Any]:
    """Looks up a grocery or commodity term and returns its outlook, or why no price is available."""
    match = find_commodity(q)
    if not match.get("found"):
        return match
    for row in outlook_all()["commodities"]:
        if row["name"] == match["commodity"]:
            return {"found": True, "outlook": row}
    return {"found": False, "message": "No price data is available for this commodity right now."}
