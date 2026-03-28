# src/tools/fear_greed.py
import requests

FEAR_GREED_URL = "https://api.alternative.me/fng/"

_cached_score: int = 50
_cached_label: str = "Neutral"


def fetch_fear_greed() -> tuple[int, str]:
    """
    Returns (score, label).
    Falls back to last cached value on failure.
    """
    global _cached_score, _cached_label
    try:
        resp = requests.get(FEAR_GREED_URL, timeout=10)
        resp.raise_for_status()
        data = resp.json()["data"][0]
        _cached_score = int(data["value"])
        _cached_label = data["value_classification"]
        return _cached_score, _cached_label
    except Exception as e:
        print(f"  [fear_greed] Failed: {e}. Using cached: {_cached_score}.")
        return _cached_score, _cached_label