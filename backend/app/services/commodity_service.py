"""
Commodity outlook: trend, momentum and range position for international futures, with the reasons
behind each rating and the macro drivers that matter for that commodity.

Prices are international futures quoted in USD. Indian (MCX) contracts track these closely,
converted at the rupee rate, so the outlook applies to both.
"""
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from app.services.data_fetcher import DataFetcher
from app.services.macro_service import MacroService
from app.services.ttl_cache import ttl_cache
from app.config import settings

COMMODITIES = [
    {"name": "Gold", "ticker": "GC=F", "unit": "USD/oz", "macro": ["dxy", "us10y"]},
    {"name": "Silver", "ticker": "SI=F", "unit": "USD/oz", "macro": ["dxy", "us10y"]},
    {"name": "Crude Oil (Brent)", "ticker": "BZ=F", "unit": "USD/bbl", "macro": ["dxy"]},
    {"name": "Natural Gas", "ticker": "NG=F", "unit": "USD/MMBtu", "macro": []},
    {"name": "Copper", "ticker": "HG=F", "unit": "USD/lb", "macro": ["dxy"]},
    {"name": "Aluminium", "ticker": "ALI=F", "unit": "USD/t", "macro": ["dxy"]},
    {"name": "Platinum", "ticker": "PL=F", "unit": "USD/oz", "macro": ["dxy", "us10y"]},
]


def _rsi(close: pd.Series, n: int = 14) -> float:
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(n).mean()
    loss = (-delta.clip(upper=0)).rolling(n).mean()
    rs = gain / loss.replace(0, np.nan)
    return float((100 - 100 / (1 + rs)).iloc[-1])


def _metrics(df: pd.DataFrame) -> Dict[str, Any]:
    c = df["Close"].astype(float)
    last = float(c.iloc[-1])
    sma50 = float(c.rolling(50).mean().iloc[-1])
    sma200 = float(c.rolling(200).mean().iloc[-1]) if len(c) >= 200 else float(c.mean())
    ema12, ema26 = c.ewm(span=12).mean(), c.ewm(span=26).mean()
    macd_hist = float((ema12 - ema26 - (ema12 - ema26).ewm(span=9).mean()).iloc[-1])
    hi, lo = float(c.tail(252).max()), float(c.tail(252).min())
    ret_1m = (last / float(c.iloc[-22]) - 1) * 100 if len(c) > 22 else None
    ret_3m = (last / float(c.iloc[-64]) - 1) * 100 if len(c) > 64 else None
    vol = float(c.pct_change().tail(20).std() * np.sqrt(252) * 100)
    return {"last": round(last, 2), "sma50": round(sma50, 2), "sma200": round(sma200, 2),
            "rsi14": round(_rsi(c), 1), "macd_hist": round(macd_hist, 3),
            "high_52w": round(hi, 2), "low_52w": round(lo, 2),
            "position_52w_pct": round((last - lo) / (hi - lo) * 100, 1) if hi > lo else None,
            "return_1m_pct": round(ret_1m, 2) if ret_1m is not None else None,
            "return_3m_pct": round(ret_3m, 2) if ret_3m is not None else None,
            "volatility_20d_pct": round(vol, 1)}


def _outlook(m: Dict[str, Any]) -> Dict[str, Any]:
    """Each rule adds or subtracts a point and records the reason in plain words."""
    score, reasons = 0, []
    if m["last"] > m["sma50"]:
        score += 1; reasons.append(f"Price is above its 50-day average ({m['sma50']}), a short-term uptrend.")
    else:
        score -= 1; reasons.append(f"Price is below its 50-day average ({m['sma50']}), a short-term downtrend.")
    if m["sma50"] > m["sma200"]:
        score += 1; reasons.append("The 50-day average is above the 200-day average, a longer-term uptrend.")
    else:
        score -= 1; reasons.append("The 50-day average is below the 200-day average, a longer-term downtrend.")
    if m["rsi14"] >= 55:
        score += 1; reasons.append(f"RSI is {m['rsi14']}, showing positive momentum.")
    elif m["rsi14"] <= 45:
        score -= 1; reasons.append(f"RSI is {m['rsi14']}, showing weak momentum.")
    else:
        reasons.append(f"RSI is {m['rsi14']}, neutral momentum.")
    if m["macd_hist"] > 0:
        score += 1; reasons.append("MACD histogram is positive: momentum is rising.")
    else:
        score -= 1; reasons.append("MACD histogram is negative: momentum is falling.")
    r3 = m.get("return_3m_pct")
    if r3 is not None and r3 > 5:
        score += 1; reasons.append(f"Up {r3}% over three months.")
    elif r3 is not None and r3 < -5:
        score -= 1; reasons.append(f"Down {abs(r3)}% over three months.")
    pos = m.get("position_52w_pct")
    if pos is not None and pos >= 70:
        score += 1; reasons.append(f"Trading in the upper part of its 52-week range ({pos}%).")
    elif pos is not None and pos <= 30:
        score -= 1; reasons.append(f"Trading in the lower part of its 52-week range ({pos}%).")
    rating = "Bullish" if score >= 3 else ("Bearish" if score <= -3 else "Neutral")
    return {"rating": rating, "score": score, "reasons": reasons}


def _macro_reasons(keys: List[str], market: List[Dict[str, Any]]) -> List[str]:
    by = {m["name"]: m for m in market}
    out = []
    dxy = by.get("US Dollar Index (DXY)")
    y10 = by.get("US 10-Yr Treasury")
    if "dxy" in keys and dxy and dxy.get("change_1m_pct") is not None:
        ch = dxy["change_1m_pct"]
        direction = "weaker" if ch < 0 else "stronger"
        effect = "supports" if ch < 0 else "pressures"
        out.append(f"US dollar index moved {ch:+.2f}% in a month: a {direction} dollar {effect} dollar-priced commodities.")
    if "us10y" in keys and y10 and y10.get("current_value") is not None:
        lvl = y10["current_value"]
        out.append(f"US 10-year yield at {lvl}%: " + ("high real yields weigh on non-yielding metals."
                                                    if lvl >= 4.5 else "moderate yields give metals some support."))
    return out


@ttl_cache(settings.CACHE_TTL_PRICES)
def outlook_all() -> Dict[str, Any]:
    market = MacroService.get_market_indicators()
    rows = []
    for c in COMMODITIES:
        df = DataFetcher.fetch_history(c["ticker"], period="1y", interval="1d")
        if df is None or df.empty or len(df) < 60:
            rows.append({"name": c["name"], "ticker": c["ticker"], "unit": c["unit"], "error": "No price data"})
            continue
        m = _metrics(df)
        o = _outlook(m)
        o["reasons"] += _macro_reasons(c["macro"], market)
        rows.append({"name": c["name"], "ticker": c["ticker"], "unit": c["unit"], "metrics": m, **o})
    return {"commodities": rows,
            "note": "International futures in USD. MCX contracts track these prices, converted at the rupee rate."}
