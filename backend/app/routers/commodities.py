from typing import Any, Dict
from fastapi import APIRouter
from app.services.commodity_service import outlook_all, find_commodity, agmark_outlook, NO_FUTURES_ITEMS

router = APIRouter(prefix="/commodities", tags=["Commodity Outlook"])

@router.get("/outlook")
def commodity_outlook() -> Dict[str, Any]:
    return outlook_all()


@router.get("/search")
def commodity_search(q: str = "") -> Dict[str, Any]:
    """Looks up a grocery or commodity term and returns its outlook, or why no price is available."""
    match = find_commodity(q)
    if not match.get("found") and match.get("item") and match["item"] in AGMARK_LABELS():
        row = agmark_outlook(match["item"])
        if row:
            return {"found": True, "outlook": row}
        from app.config import settings
        if not settings.DATA_GOV_IN_API_KEY:
            return {"found": False, "message": "Spice and dry-fruit prices come from Agmarknet. Add the data.gov.in API key (DATA_GOV_IN_API_KEY) to see the outlook."}
        return {"found": False, "message": f"No Agmarknet price data was found for {match['item']} in the last year."}
    if not match.get("found"):
        return match
    for row in outlook_all()["commodities"]:
        if row["name"] == match["commodity"]:
            return {"found": True, "outlook": row}
    return {"found": False, "message": "No price data is available for this commodity right now."}


def AGMARK_LABELS():
    from app.services.commodity_service import AGMARK_NAMES
    return set(AGMARK_NAMES)
