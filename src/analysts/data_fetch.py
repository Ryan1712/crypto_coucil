# src/analysts/data_fetch.py
#
# Node 1: Thu thập toàn bộ market data
# Gộp tất cả tools vào 1 node — output là MarketSnapshot
# shared cho cả 3 analysts parallel

import json
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

from src.core.config import settings
from src.core.state import AgentState, MarketSnapshot, NewsItem
from src.tools.price_fetcher import fetch_market_data
from src.tools.indicator_calc import compute_indicators
from src.tools.derivatives_fetcher import fetch_derivatives
from src.tools.news_fetcher import fetch_news
from src.tools.fear_greed import fetch_fear_greed
from src.tools.vector_store import search_strategies, search_risk_rules

_llm = ChatOpenAI(
    model=settings.TECHNICAL_MODEL,
    temperature=0.1,
    api_key=settings.OPENAI_API_KEY,
)

_sentiment_prompt = ChatPromptTemplate.from_messages([
    (
        "system",
        "Score each headline as positive, negative, or neutral. "
        "Return ONLY a JSON array of strings. No explanation. No markdown. "
        'Example: ["positive", "negative", "neutral"]'
    ),
    ("human", "Score these headlines:\n{headlines}"),
])


def run(state: AgentState) -> dict:
    """
    Node 1: Fetch all market data + score news sentiment.
    Input:  coin, symbol từ state
    Output: market (MarketSnapshot)
    """
    coin   = state.coin
    symbol = state.symbol
    print(f"\n[Thu thập dữ liệu] {state.display_name}...")

    # ── Fetch all data ──
    market_data  = fetch_market_data(coin)
    indicators   = compute_indicators(coin)
    derivatives  = fetch_derivatives(coin)
    fg_score, fg_label = fetch_fear_greed()
    news_items   = fetch_news(coin, retry_count=state.retry_count)

    print(f"  ✓ Giá: ${market_data.price_usd:,.0f} ({market_data.change_24h_pct:+.2f}%)")
    print(f"  ✓ RSI: {indicators.rsi} | EMA: {indicators.ema_cross} | BB: {indicators.bb_position}")
    print(f"  ✓ Funding: {derivatives.funding_rate:+.3f}% | L/S: {derivatives.long_short_ratio}")
    print(f"  ✓ Fear & Greed: {fg_score} ({fg_label})")


    # ── Score news sentiment (1 LLM batch call) ──
    news_sentiment_score = 0
    if news_items:
        try:
            headlines = "\n".join(f"{i+1}. {n.title}" for i, n in enumerate(news_items))
            chain  = _sentiment_prompt | _llm
            result = chain.invoke({"headlines": headlines})
            raw    = result.content.strip().replace("```json","").replace("```","")
            scores = json.loads(raw)
            score_map = {"positive": 20, "negative": -20, "neutral": 0}
            for i, item in enumerate(news_items):
                if i < len(scores):
                    item.sentiment = scores[i]
            news_sentiment_score = max(-100, min(100,
                sum(score_map.get(n.sentiment, 0) for n in news_items)
            ))
            print(f"  ✓ News sentiment: {news_sentiment_score}")
        except Exception as e:
            print(f"  ⚠ News scoring failed: {e}")

    # ── RAG: query cả 2 knowledge bases ──
    condition_query = _build_condition_query(
        market_data, indicators, derivatives, fg_score, news_sentiment_score
    )
    matched_strategies = search_strategies(condition_query, k=2)
    matched_risk_rules = search_risk_rules(condition_query, k=2)

    print(f"  ✓ Chiến lược phù hợp: {matched_strategies[0]['title'] if matched_strategies else 'none'}")

    print(f"  ✓ Quy tắc rủi ro: {matched_risk_rules[0]['title'] if matched_risk_rules else 'none'}")


    snapshot = MarketSnapshot(
        coin=coin,
        symbol=symbol,
        display_name=state.display_name,
        market_data=market_data,
        indicators=indicators,
        derivatives=derivatives,
        fear_greed_score=fg_score,
        fear_greed_label=fg_label,
        news_items=news_items,
        news_sentiment_score=news_sentiment_score,
        matched_strategies=matched_strategies,
        matched_risk_rules=matched_risk_rules,
    )

    return {"market": snapshot}


def _build_condition_query(md, ind, deriv, fg, ns) -> str:
    parts = [
        f"price ${md.price_usd:,.0f}",
        f"24h change {md.change_24h_pct:+.1f}%",
        f"RSI {ind.rsi:.0f}",
        f"MACD {ind.macd_signal}",
        f"Bollinger {ind.bb_position}",
        f"macro {ind.macro_trend}",
        f"mid trend {ind.mid_trend}",
        f"funding {deriv.funding_label}",
        f"long short {deriv.ls_label}",
        f"fear greed {fg}",
        "negative news" if ns < -30 else "positive news" if ns > 30 else "neutral news",
    ]
    return ", ".join(parts)