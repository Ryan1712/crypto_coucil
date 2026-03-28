# src/tools/derivatives_fetcher.py
#
# Lấy dữ liệu từ Binance Futures (free, no key needed)
# funding_rate:      dương cao = overleveraged long = dễ bị dump
# long_short_ratio:  > 2.0 = quá nhiều long = contrarian sell signal
# open_interest:     tăng cùng price = confirm trend

import requests
from pydantic import BaseModel
from src.core.state import DerivativesData

BINANCE_FUTURES = "https://fapi.binance.com/fapi/v1"
BINANCE_SYMBOLS = {
    "bitcoin":  "BTCUSDT",
    "ethereum": "ETHUSDT",
    "solana":   "SOLUSDT",
    "bnb":      "BNBUSDT",
}


def fetch_derivatives(coin: str = "bitcoin") -> DerivativesData:
    symbol = BINANCE_SYMBOLS.get(coin, "BTCUSDT")
    try:
        funding_rate  = _fetch_funding_rate(symbol)
        ls_ratio      = _fetch_long_short_ratio(symbol)
        oi, oi_change = _fetch_open_interest(symbol)

        if funding_rate > 0.02:
            funding_label = "high_long"
        elif funding_rate < -0.01:
            funding_label = "high_short"
        else:
            funding_label = "neutral"

        # squezee condition
        if ls_ratio > 2.0:
            ls_label = "overleveraged_long"
        elif ls_ratio < 0.5:
            ls_label = "overleveraged_short"
        else:
            ls_label = "neutral"

        return DerivativesData(
            funding_rate=round(funding_rate, 4),
            funding_label=funding_label,
            long_short_ratio=round(ls_ratio, 2),
            ls_label=ls_label,
            open_interest=round(oi, 0),
            oi_change_pct=round(oi_change, 2),
        )
    except Exception as e:
        print(f"  [derivatives] Failed: {e}. Returning defaults.")
        return DerivativesData()

# positive: longs pay shorts, negative: shorts pay logng
def _fetch_funding_rate(symbol: str) -> float:
    resp = requests.get(
        f"{BINANCE_FUTURES}/premiumIndex",
        params={"symbol": symbol},
        timeout=10,
    )
    resp.raise_for_status()
    return float(resp.json()["lastFundingRate"]) * 100


def _fetch_long_short_ratio(symbol: str) -> float:

    endpoints = [
        f"{BINANCE_FUTURES}/globalLongShortAccountRatio",
        f"{BINANCE_FUTURES}/topLongShortPositionRatio",
        f"{BINANCE_FUTURES}/topLongShortAccountRatio",
    ]
    for url in endpoints:
        try:
            resp = requests.get(
                url,
                params={"symbol": symbol, "period": "5m", "limit": 1},
                timeout=10,
            )
            resp.raise_for_status()
            data = resp.json()
            if data:
                return float(data[0]["longShortRatio"])
        except Exception:
            continue
    return 1.0

# current OI: up with price = bullish, up with down = bearish
def _fetch_open_interest(symbol: str) -> tuple[float, float]:
    try:
        resp = requests.get(
            f"{BINANCE_FUTURES}/openInterest",
            params={"symbol": symbol},
            timeout=10,
        )
        resp.raise_for_status()
        current_oi = float(resp.json()["openInterest"])
    except Exception:
        return 0.0, 0.0

    # OI history — nhiều endpoint thử
    try:
        resp2 = requests.get(
            f"{BINANCE_FUTURES}/openInterestHist",
            params={"symbol": symbol, "period": "1h", "limit": 2},
            timeout=10,
        )
        resp2.raise_for_status()
        hist = resp2.json()
        if len(hist) >= 2:
            prev_oi   = float(hist[0]["sumOpenInterest"])
            curr_oi   = float(hist[1]["sumOpenInterest"])
            oi_change = ((curr_oi - prev_oi) / prev_oi * 100) if prev_oi > 0 else 0.0
            return current_oi, oi_change
    except Exception:
        pass

    return current_oi, 0.0