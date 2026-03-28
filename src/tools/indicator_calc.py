# src/tools/indicator_calc.py
import requests
import numpy as np
from src.core.state import TechnicalIndicators

BINANCE_KLINES_URL = "https://api.binance.com/api/v3/klines"
BINANCE_SYMBOLS = {
    "bitcoin":  "BTCUSDT",
    "ethereum": "ETHUSDT",
    "solana":   "SOLUSDT",
    "bnb":      "BNBUSDT",
}

def _fetch_klines(interval: str, limit: int,
                  coin: str = "bitcoin") -> np.ndarray:
    symbol = BINANCE_SYMBOLS.get(coin, "BTCUSDT")
    resp = requests.get(
        BINANCE_KLINES_URL,
        params={"symbol": symbol, "interval": interval, "limit": limit},
        timeout=10,
    )
    resp.raise_for_status()
    raw = resp.json()
    return np.array([
        [float(c[1]), float(c[2]), float(c[3]), float(c[4]), float(c[5])]
        for c in raw
    ])


def _ema(values: np.ndarray, period: int) -> np.ndarray:
    ema = np.zeros_like(values)
    k = 2 / (period + 1)
    ema[period - 1] = np.mean(values[:period])
    for i in range(period, len(values)):
        ema[i] = values[i] * k + ema[i - 1] * (1 - k)
    return ema


def _rsi(closes: np.ndarray, period: int = 14) -> float:
    if len(closes) < period + 1:
        return 50.0
    deltas    = np.diff(closes[-period * 2:])
    gains     = np.where(deltas > 0, deltas, 0.0)
    losses    = np.where(deltas < 0, -deltas, 0.0)
    avg_gain  = np.mean(gains[-period:])
    avg_loss  = np.mean(losses[-period:])
    if avg_loss == 0:
        return 100.0
    if avg_gain == 0:
        return 0.0
    rs = avg_gain / avg_loss
    return round(100 - (100 / (1 + rs)), 2)


def _rsi_series(closes: np.ndarray, period: int = 14) -> np.ndarray:
    """Returns RSI for each candle — chỉ tính từ candle có đủ data."""
    vals = np.full(len(closes), 50.0)
    for i in range(period + 1, len(closes)):
        vals[i] = _rsi(closes[max(0, i - period * 3):i + 1], period)
    return vals


def _macd_signal(closes: np.ndarray) -> str:
    ema12 = _ema(closes, 12)
    ema26 = _ema(closes, 26)
    macd  = ema12 - ema26
    sig   = _ema(macd[25:], 9)
    if macd[-1] > sig[-1] and macd[-2] <= sig[-2]:
        return "bullish"
    if macd[-1] < sig[-1] and macd[-2] >= sig[-2]:
        return "bearish"
    return "bullish" if macd[-1] > sig[-1] else "bearish"


def _bb_position(closes: np.ndarray, period: int = 20) -> str:
    sma   = np.mean(closes[-period:])
    std   = np.std(closes[-period:])
    upper = sma + 2 * std
    lower = sma - 2 * std
    bw    = (upper - lower) / sma
    price = closes[-1]
    if bw < 0.04:
        return "squeeze"
    if price > upper:
        return "above_upper"
    if price < lower:
        return "below_lower"
    return "inside"


def _atr(highs, lows, closes, period: int = 14) -> float:
    tr = np.maximum(
        highs[1:] - lows[1:],
        np.maximum(np.abs(highs[1:] - closes[:-1]),
                   np.abs(lows[1:]  - closes[:-1]))
    )
    return float(np.mean(tr[-period:]))


def _divergence(closes: np.ndarray, rsi_vals: np.ndarray,
                lookback: int = 5) -> str:
    if len(closes) < lookback + 1:
        return "NONE"
    if closes[-1] < closes[-lookback] and rsi_vals[-1] > rsi_vals[-lookback]:
        return "BULLISH"
    if closes[-1] > closes[-lookback] and rsi_vals[-1] < rsi_vals[-lookback]:
        return "BEARISH"
    return "NONE"


def _support_resistance(highs, lows, closes):
    supports, resistances = [], []
    n = min(50, len(lows))
    for i in range(2, n - 2):
        if lows[i] < lows[i-1] and lows[i] < lows[i-2] \
           and lows[i] < lows[i+1] and lows[i] < lows[i+2]:
            supports.append(lows[i])
        if highs[i] > highs[i-1] and highs[i] > highs[i-2] \
           and highs[i] > highs[i+1] and highs[i] > highs[i+2]:
            resistances.append(highs[i])
    price = closes[-1]
    sup = max((s for s in supports if s < price), default=price * 0.97)
    res = min((r for r in resistances if r > price), default=price * 1.03)
    return float(sup), float(res)


def _mid_trend(closes: np.ndarray) -> str:
    if len(closes) < 50:
        return "SIDEWAYS"
    ema20 = _ema(closes, 20)
    ema50 = _ema(closes, 50)
    price = closes[-1]
    if ema20[-1] > ema50[-1] and price > ema20[-1]:
        return "UP"
    if ema20[-1] < ema50[-1] and price < ema20[-1]:
        return "DOWN"
    return "SIDEWAYS"


def _macro_trend(closes_1d: np.ndarray) -> str:
    if len(closes_1d) < 200:
        return "BULL"
    ema200 = _ema(closes_1d, 200)
    return "BULL" if closes_1d[-1] > ema200[-1] else "BEAR"


def compute_indicators(coin: str = "bitcoin") -> TechnicalIndicators:
    """Never raises — returns defaults on failure."""
    try:
        c4h = _fetch_klines("4h", 50, coin)
        c1d = _fetch_klines("1d", 210, coin)

        highs  = c4h[:, 1]
        lows   = c4h[:, 2]
        closes = c4h[:, 3]
        vols   = c4h[:, 4]

        rsi_val  = _rsi(closes)
        rsi_ser  = _rsi_series(closes)
        div      = _divergence(closes, rsi_ser)
        macd     = _macd_signal(closes)
        bb       = _bb_position(closes)
        atr      = _atr(highs, lows, closes)
        sup, res = _support_resistance(highs, lows, closes)
        mid      = _mid_trend(closes)
        macro    = _macro_trend(c1d[:, 3])
        avg_vol  = float(np.mean(vols[-20:]))
        vol_r    = float(vols[-1] / avg_vol) if avg_vol > 0 else 1.0
        stoch_val, stoch_sig = _stochastic_rsi(closes)
        ema_cross_sig        = _ema_cross(closes)

        return TechnicalIndicators(
            rsi=rsi_val,
            rsi_divergence=div,
            stoch_rsi=stoch_val,
            stoch_rsi_signal=stoch_sig,  
            ema_cross=ema_cross_sig,
            macd_signal=macd,
            bb_position=bb,
            volume_ratio=round(vol_r, 2),
            mid_trend=mid,
            macro_trend=macro,
            nearest_support=round(sup, 2),
            nearest_resistance=round(res, 2),
            atr=round(atr, 2),
        )
    except Exception as e:
        print(f"  [indicator_calc] Failed: {e}. Returning defaults.")
        return TechnicalIndicators()
    
def _stochastic_rsi(closes: np.ndarray, period: int = 14,
                    smooth_k: int = 3) -> tuple[float, str]:
    """
    Stochastic RSI — nhạy hơn RSI thường.
    Trả về giá trị 0-100 và label.
    """
    rsi_vals = _rsi_series(closes, period)

    # Tính %K của RSI
    min_rsi = np.min(rsi_vals[-period:])
    max_rsi = np.max(rsi_vals[-period:])

    if max_rsi == min_rsi:
        stoch = 50.0
    else:
        stoch = (rsi_vals[-1] - min_rsi) / (max_rsi - min_rsi) * 100

    # Smooth
    if len(rsi_vals) >= period + smooth_k:
        stoch_series = np.array([
            (rsi_vals[i] - np.min(rsi_vals[i-period:i]))
            / (np.max(rsi_vals[i-period:i]) - np.min(rsi_vals[i-period:i]) + 1e-9)
            * 100
            for i in range(period, len(rsi_vals))
        ])
        stoch = float(np.mean(stoch_series[-smooth_k:]))

    if stoch < 20:
        label = "oversold"
    elif stoch > 80:
        label = "overbought"
    else:
        label = "neutral"

    return round(stoch, 2), label


def _ema_cross(closes: np.ndarray,
               fast: int = 9, slow: int = 21) -> str:
    """
    EMA 9/21 cross — phản ứng nhanh hơn MACD.
    bullish_cross: EMA9 vừa cắt lên trên EMA21
    bearish_cross: EMA9 vừa cắt xuống dưới EMA21
    """
    if len(closes) < slow + 2:
        return "neutral"

    ema_fast = _ema(closes, fast)
    ema_slow = _ema(closes, slow)

    # Cross detection: so sánh candle hiện tại và trước
    curr_above = ema_fast[-1] > ema_slow[-1]
    prev_above = ema_fast[-2] > ema_slow[-2]

    if curr_above and not prev_above:
        return "bullish_cross"
    if not curr_above and prev_above:
        return "bearish_cross"
    if curr_above:
        return "bullish"
    return "bearish"