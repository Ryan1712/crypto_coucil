# src/tools/price_fetcher.py
import requests
from src.core.state import MarketData

COINGECKO_URL = "https://api.coingecko.com/api/v3/coins/{coin}"
BINANCE_TICKER_URL = "https://api.binance.com/api/v3/ticker/24hr"

BINANCE_SYMBOLS = {
    "bitcoin":  "BTCUSDT",
    "ethereum": "ETHUSDT",
    "solana":   "SOLUSDT",
    "bnb":      "BNBUSDT",
}


def fetch_market_data(coin: str = "bitcoin") -> MarketData:
    try:
        return _from_coingecko(coin)
    except Exception as e:
        print(f"  [price_fetcher] CoinGecko failed: {e}. Trying Binance...")
    try:
        return _from_binance_ticker(coin)
    except Exception as e:
        print(f"  [price_fetcher] Binance failed: {e}. Returning empty.")
        return MarketData()


def _from_coingecko(coin: str) -> MarketData:
    resp = requests.get(
        COINGECKO_URL.format(coin=coin),
        params={"localization": "false", "tickers": "false",
                "community_data": "false", "developer_data": "false"},
        timeout=10,
    )
    resp.raise_for_status()
    m = resp.json()["market_data"]
    return MarketData(
        price_usd=m["current_price"]["usd"],
        change_24h_pct=m["price_change_percentage_24h"],
        volume_24h=m["total_volume"]["usd"],
        market_cap=m["market_cap"]["usd"],
        high_24h=m["high_24h"]["usd"],
        low_24h=m["low_24h"]["usd"],
    )


def _from_binance_ticker(coin: str) -> MarketData:
    symbol = BINANCE_SYMBOLS.get(coin, "BTCUSDT")
    resp = requests.get(
        BINANCE_TICKER_URL,
        params={"symbol": symbol},
        timeout=10,
    )
    resp.raise_for_status()
    d = resp.json()
    return MarketData(
        price_usd=float(d["lastPrice"]),
        change_24h_pct=float(d["priceChangePercent"]),
        volume_24h=float(d["quoteVolume"]),
        market_cap=0.0,
        high_24h=float(d["highPrice"]),
        low_24h=float(d["lowPrice"]),
    )