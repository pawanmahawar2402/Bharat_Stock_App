"""
Daily mandi (market) prices from Agmarknet, published by the Government of India on data.gov.in.
Modal price is Rs per quintal, averaged across markets for each arrival date.
Requires a free data.gov.in API key in the DATA_GOV_IN_API_KEY setting.
"""
import logging
from typing import Optional

import pandas as pd
import requests

from app.config import settings
from app.services.ttl_cache import ttl_cache

logger = logging.getLogger(__name__)

RESOURCE = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"
PAGE = 1000
MAX_PAGES = 60


@ttl_cache(12 * 3600)
def daily_series(commodity: str, days: int = 365) -> Optional[pd.DataFrame]:
    """Daily average modal price for one Agmarknet commodity name, or None if unavailable."""
    key = settings.DATA_GOV_IN_API_KEY
    if not key:
        return None
    rows = []
    offset = 0
    for _ in range(MAX_PAGES):
        params = {"api-key": key, "format": "json", "limit": PAGE, "offset": offset,
                  "filters[commodity]": commodity}
        try:
            r = requests.get(RESOURCE, params=params, timeout=30)
            r.raise_for_status()
            batch = r.json().get("records", [])
        except Exception as e:
            logger.warning(f"Agmarknet request failed for {commodity}: {e}")
            break
        if not batch:
            break
        rows.extend(batch)
        if len(batch) < PAGE:
            break
        offset += PAGE
    if not rows:
        return None
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["arrival_date"], format="%d/%m/%Y", errors="coerce")
    for col in ("modal_price", "min_price", "max_price"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["date", "modal_price"])
    cutoff = df["date"].max() - pd.Timedelta(days=days)
    df = df[df["date"] >= cutoff]
    daily = df.groupby("date").agg(Close=("modal_price", "mean"), High=("max_price", "max"),
                                   Low=("min_price", "min"), Volume=("modal_price", "size")).sort_index()
    return daily if len(daily) >= 60 else None
