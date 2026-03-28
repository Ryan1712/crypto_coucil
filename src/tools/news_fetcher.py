# src/tools/news_fetcher.py
from tavily import TavilyClient
from src.core.config import settings
from src.core.state import NewsItem

_client = TavilyClient(api_key=settings.TAVILY_API_KEY)

COIN_NAMES = {
    "bitcoin":  "Bitcoin BTC",
    "ethereum": "Ethereum ETH",
    "solana":   "Solana SOL",
    "bnb":      "BNB Binance",
}

QUERIES = [
    "Bitcoin BTC news today",
    "Bitcoin crash reason today",
    "Bitcoin whale exchange inflow today",
]


def fetch_news(coin: str = "bitcoin",
               retry_count: int = 0) -> list[NewsItem]:
    coin_name = COIN_NAMES.get(coin, "Bitcoin BTC")
    queries = [
        f"{coin_name} crypto news today",
        f"{coin_name} price crash reason today",
        f"{coin_name} whale movement on-chain today",
    ]
    query = queries[min(retry_count, len(queries) - 1)]

    try:
        resp = _client.search(query=query, max_results=5, search_depth="basic")
        return [
            NewsItem(
                title=r.get("title", ""),
                snippet=r.get("content", "")[:200],
                sentiment="neutral",
            )
            for r in resp.get("results", [])
        ]
    except Exception as e:
        print(f"  [news_fetcher] Failed: {e}. Returning empty.")
        return []