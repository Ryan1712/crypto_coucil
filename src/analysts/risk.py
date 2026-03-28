# src/analysts/risk.py
#
# Risk Analyst — Claude Sonnet
# Chuyên môn: downside protection, risk/reward, position sizing
# Tính cách: conservative, skeptical, always asks "what can go wrong?"

import json
from langchain_anthropic import ChatAnthropic
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from src.core.config import settings
from src.core.state import AgentState, AnalystOpinion

_llm = ChatAnthropic(
    model=settings.RISK_MODEL,
    temperature=settings.LLM_TEMPERATURE,
    api_key=settings.ANTHROPIC_API_KEY,
)

_prompt = ChatPromptTemplate.from_messages([
    (
        "system",
        "QUAN TRỌNG: Trả lời bằng tiếng Việt.\n\n"
        "Bạn là risk manager với 1 nhiệm vụ duy nhất: tìm lý do để KHÔNG vào lệnh. "
        "Bạn là người bi quan nhất trong team. "
        "Luôn hỏi: nếu setup này sai thì mất bao nhiêu? "
        "Tập trung vào: funding rate có traps không, "
        "support có thực sự hold không hay chỉ là weak level, "
        "nếu BTC phá support này thì next support ở đâu, mất bao nhiêu %. "
        "Chỉ đồng ý BUY khi R:R > 2.0 VÀ không có overleveraged long."
    ),
    (
        "human",
        """Phân tích rủi ro {coin} và trả về quan điểm của bạn BẰNG TIẾNG VIỆT

Derivatives data:
Funding Rate: {funding_rate:+.3f}% ({funding_label})
Long/Short Ratio: {ls_ratio} ({ls_label})
Open Interest Change: {oi_change:+.2f}%

Market context:
Price: ${price:,.0f} | 24h: {change_24h:+.1f}%
Fear & Greed: {fg_score} ({fg_label})
News Sentiment: {news_score}
Support: ${support:,.0f} | ATR: ${atr:,.0f}
BB Position: {bb_position}

Risk rule matched: {risk_rule}

Return JSON:
{{
  "signal": "BUY|SELL|HOLD|WATCH",
  "confidence": 0-100,
  "reasoning": "2-3 sentence risk assessment",
  "key_factors": ["factor1", "factor2", "factor3"],
  "concerns": ["concern1", "concern2", "concern3"]
}}"""
    ),
])


def run(state: AgentState) -> dict:
    """
    Risk Analyst node — runs in parallel with technical and macro.
    Input:  state.market (MarketSnapshot)
    Output: risk_opinion (AnalystOpinion)
    """
    print("\n[Risk Analyst - Claude] Analyzing...")

    m = state.market
    if not m or not m.market_data:
        return {"risk_opinion": AnalystOpinion(
            analyst="risk", llm_model=settings.RISK_MODEL,
            signal="HOLD", confidence=0,
            reasoning="No market data available.",
        )}

    md    = m.market_data
    ind   = m.indicators
    deriv = m.derivatives
    rule  = m.matched_risk_rules[0]["title"] if m.matched_risk_rules else "N/A"

    try:
        chain = _prompt | _llm | StrOutputParser()
        raw   = chain.invoke({
            "coin":          state.display_name,
            "funding_rate":  deriv.funding_rate if deriv else 0.0,
            "funding_label": deriv.funding_label if deriv else "neutral",
            "ls_ratio":      deriv.long_short_ratio if deriv else 1.0,
            "ls_label":      deriv.ls_label if deriv else "neutral",
            "oi_change":     deriv.oi_change_pct if deriv else 0.0,
            "price":         md.price_usd,
            "change_24h":    md.change_24h_pct,
            "fg_score":      m.fear_greed_score,
            "fg_label":      m.fear_greed_label,
            "news_score":    m.news_sentiment_score,
            "support":       ind.nearest_support if ind else 0,
            "atr":           ind.atr if ind else 0,
            "bb_position":   ind.bb_position if ind else "inside",
            "risk_rule":     rule,
        })

        clean   = raw.replace("```json","").replace("```","").strip()
        data    = json.loads(clean)

        opinion = AnalystOpinion(
            analyst="risk",
            llm_model=settings.RISK_MODEL,
            signal=data.get("signal", "HOLD"),
            confidence=int(data.get("confidence", 50)),
            reasoning=data.get("reasoning", ""),
            key_factors=data.get("key_factors", []),
            concerns=data.get("concerns", []),
        )

    except Exception as e:
        print(f"  ⚠ Risk analyst failed: {e}")
        opinion = AnalystOpinion(
            analyst="risk", llm_model=settings.RISK_MODEL,
            signal="HOLD", confidence=0, reasoning=f"Error: {e}",
        )

    print(f"  ✓ Signal: {opinion.signal} ({opinion.confidence}%)")
    return {"risk_opinion": opinion}