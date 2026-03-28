# src/analysts/macro.py
#
# Macro Analyst — Gemini
# Chuyên môn: big picture, market cycles, sentiment, on-chain
# Tính cách: contrarian, thinks in weeks not hours

import json
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from src.core.config import settings
from src.core.state import AgentState, AnalystOpinion

_llm = ChatGoogleGenerativeAI(
    model=settings.MACRO_MODEL,
    temperature=settings.LLM_TEMPERATURE,
    google_api_key=settings.GOOGLE_API_KEY,
    convert_system_message_to_human=True,
)

_prompt = ChatPromptTemplate.from_messages([
    (
        "system",
        "QUAN TRỌNG: Trả lời bằng tiếng Việt.\n\n"
        "Bạn là macro analyst — bạn KHÔNG care về RSI hay MACD. "
        "Bạn chỉ care về: chúng ta đang ở đâu trong cycle 4 năm của BTC? "
        "Halving gần nhất là khi nào, thường tăng mạnh nhất vào tháng nào sau halving? "
        "DXY đang mạnh hay yếu — ảnh hưởng gì đến BTC? "
        "Institutional flow đang vào hay ra? "
        "Đừng bao giờ repeat lại F&G score — analyst khác đã nói rồi. "
        "Nói điều mà 2 analyst kia KHÔNG nói."
    ),
    (
        "human",
        """Phân tích dữ liệu vĩ mô {coin} và trả về quan điểm của bạn BẰNG TIẾNG VIỆT

Sentiment:
Fear & Greed: {fg_score} ({fg_label})
News sentiment score: {news_score}
Top headlines: {headlines}

Market context:
Price: ${price:,.0f} | 24h: {change_24h:+.1f}%
Macro trend (EMA200 daily): {macro_trend}
Volume ratio: {vol_ratio}x average
Open Interest change: {oi_change:+.2f}%

Matched strategy context: {strategy}

Return JSON:
{{
  "signal": "BUY|SELL|HOLD|WATCH",
  "confidence": 0-100,
  "reasoning": "2-3 sentence macro analysis focusing on market cycle and sentiment",
  "key_factors": ["factor1", "factor2", "factor3"],
  "concerns": ["concern1", "concern2", "concern3"]
}}"""
    ),
])


def run(state: AgentState) -> dict:
    """
    Macro Analyst node — runs in parallel with technical and risk.
    Input:  state.market (MarketSnapshot)
    Output: macro_opinion (AnalystOpinion)
    """
    print("\n[Macro Analyst - Gemini] Analyzing...")

    m = state.market
    if not m or not m.market_data:
        return {"macro_opinion": AnalystOpinion(
            analyst="macro", llm_model=settings.MACRO_MODEL,
            signal="HOLD", confidence=0,
            reasoning="No market data available.",
        )}

    md    = m.market_data
    ind   = m.indicators
    deriv = m.derivatives

    headlines = " | ".join(
        f"{n.title} [{n.sentiment}]" for n in m.news_items[:3]
    ) or "No headlines."

    strategy = m.matched_strategies[0]["title"] if m.matched_strategies else "N/A"

    try:
        chain = _prompt | _llm | StrOutputParser()
        raw   = chain.invoke({
            "coin":        state.display_name,
            "fg_score":    m.fear_greed_score,
            "fg_label":    m.fear_greed_label,
            "news_score":  m.news_sentiment_score,
            "headlines":   headlines,
            "price":       md.price_usd,
            "change_24h":  md.change_24h_pct,
            "macro_trend": ind.macro_trend if ind else "UNKNOWN",
            "vol_ratio":   ind.volume_ratio if ind else 1.0,
            "oi_change":   deriv.oi_change_pct if deriv else 0.0,
            "strategy":    strategy,
        })

        clean   = raw.replace("```json","").replace("```","").strip()
        data    = json.loads(clean)

        opinion = AnalystOpinion(
            analyst="macro",
            llm_model=settings.MACRO_MODEL,
            signal=data.get("signal", "HOLD"),
            confidence=int(data.get("confidence", 50)),
            reasoning=data.get("reasoning", ""),
            key_factors=data.get("key_factors", []),
            concerns=data.get("concerns", []),
        )

    except Exception as e:
        print(f"  ⚠ Macro analyst failed: {e}")
        opinion = AnalystOpinion(
            analyst="macro", llm_model=settings.MACRO_MODEL,
            signal="HOLD", confidence=0, reasoning=f"Error: {e}",
        )

    print(f"  ✓ Signal: {opinion.signal} ({opinion.confidence}%)")
    return {"macro_opinion": opinion}