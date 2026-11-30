"""
Sector peer data computed in the background, not on page requests.

For each sector group the job takes the 10 largest members by market capitalisation, reads their
fundamentals, and stores the table plus the median multiples. Stock pages read the stored file, so
they stay fast. The file is written to data/sector_peers.json.
"""
import json
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from typing import Any, Dict, List, Optional, Tuple

from app.services.peer_multiples import BOUNDS, SOURCE_KEYS, _num, market_cap_of
from app.sources.registry import SourceRegistry

logger = logging.getLogger(__name__)

STORE = Path(__file__).resolve().parents[3] / "data" / "sector_peers.json"
PEERS_PER_GROUP = 10
_lock = threading.Lock()
_status: Dict[str, Any] = {"state": "idle", "built": None, "groups": 0, "error": None}
_cache: Dict[str, Any] = {}


def load() -> Dict[str, Any]:
    if not STORE.exists():
        return {}
    if not _cache or _cache.get("_mtime") != STORE.stat().st_mtime:
        with open(STORE, "r", encoding="utf-8") as f:
            data = json.load(f)
        _cache.clear()
        _cache.update(data)
        _cache["_mtime"] = STORE.stat().st_mtime
    return {k: v for k, v in _cache.items() if k != "_mtime"}


def for_group(group: Optional[str]) -> Dict[str, Any]:
    return load().get(group or "", {})


def _row(sym: str, name: str, mc: float, f: Dict[str, Any]) -> Dict[str, Any]:
    return {"symbol": sym, "name": f.get("company_name") or name, "market_cap_cr": round(mc / 1e7, 2),
            "price": f.get("current_price"), "change_1d_pct": f.get("change_1d_pct"),
            "trailing_pe": f.get("trailing_pe"), "price_to_book": f.get("price_to_book"),
            "ev_to_ebitda": f.get("enterprise_to_ebitda"), "return_on_equity": f.get("return_on_equity"),
            "change_1y_pct": f.get("change_1y_pct")}


def _medians(rows: List[Dict[str, Any]]) -> Dict[str, Optional[float]]:
    out: Dict[str, Optional[float]] = {}
    for key, field in SOURCE_KEYS.items():
        lo, hi = BOUNDS[key]
        vals = [v for v in (_num(r.get(field)) for r in rows) if v is not None and lo <= v <= hi]
        out[key] = round(median(vals), 2) if len(vals) >= 2 else None
    return out


def build(members: List[Tuple[str, str, str]], workers: int = 3) -> Dict[str, Any]:
    """members: (symbol, name, sector group). Rebuilds the whole store."""
    if not _lock.acquire(blocking=False):
        return dict(_status)
    try:
        _status.update({"state": "running", "error": None})
        groups: Dict[str, List[Tuple[str, str]]] = {}
        for sym, name, group in members:
            if group and group != "Diversified":
                groups.setdefault(group, []).append((sym, name))
        store: Dict[str, Any] = {}
        registry = SourceRegistry.from_settings()
        for group, ms in groups.items():
            with ThreadPoolExecutor(max_workers=workers) as ex:
                mcs = list(ex.map(lambda t: (market_cap_of(t[0]), t[0], t[1]), ms))
            mcs = sorted([m for m in mcs if m[0]], reverse=True)[:PEERS_PER_GROUP]
            with ThreadPoolExecutor(max_workers=workers) as ex:
                funds = list(ex.map(lambda m: registry.fundamentals(m[1]), mcs))
            rows = [_row(sym, name, mc, f) for (mc, sym, name), f in zip(mcs, funds)]
            store[group] = {"multiples": _medians(rows), "peers": rows}
        payload = dict(store)
        payload["_built"] = datetime.now(timezone.utc).isoformat()
        STORE.parent.mkdir(parents=True, exist_ok=True)
        with open(STORE, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
        _cache.clear()
        _status.update({"state": "idle", "built": payload["_built"], "groups": len(store)})
        return dict(_status)
    except Exception as e:
        logger.exception("sector build failed")
        _status.update({"state": "error", "error": str(e)})
        raise
    finally:
        _lock.release()


def status() -> Dict[str, Any]:
    return dict(_status)
