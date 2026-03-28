# src/analysts/technical.py
#
# Technical Analyst — GPT-4o
# Chuyên môn: price action, indicators, chart patterns
# Tính cách: data-driven, objective, follows numbers

import json
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from src.core.config import settings
from src.core.state import AgentState, AnalystOpinion

_llm = ChatOpenAI(
    model=settings.TECHNICAL_MODEL,
    temperature=settings.LLM_TEMPERATURE,
    api_key=settings.OPENAI_API_KEY,
)

_prompt = ChatPromptTemplate.from_messages([
    (
        "system",
        "QUAN TRỌNG: Trả lời bằng tiếng Việt.\n\n"
        "Bạn là technical analyst CỰC KỲ NGẮN GỌN và CỨNG NHẮC với số liệu. "
        "Chỉ nói những gì CHART NÓI, không phán đoán. "
        "Bắt buộc đề cập: giá hiện tại so với EMA, RSI divergence có không, "
        "volume xác nhận hay không, support/resistance cụ thể. "
        "Nếu setup không rõ ràng → WATCH, không BUY hay SELL. "
        "KHÔNG dùng câu mơ hồ như 'có thể', 'có thể dẫn đến'. "
        "Nói thẳng: setup này valid hay không valid."
    ),
    (
        "human",
        """Phân tích dữ liệu kỹ thuật {coin} và trả về quan điểm của bạn BẰNG TIẾNG VIỆT

Price: ${price:,.0f} | 24h: {change_24h:+.1f}%
RSI(14): {rsi} | Stoch RSI: {stoch_rsi} ({stoch_rsi_signal})
EMA Cross (9/21): {ema_cross}
MACD: {macd}
Bollinger: {bb_position}
Volume: {vol_ratio}x average
RSI Divergence: {divergence}
Macro trend (EMA200): {macro_trend}
Mid trend (EMA20/50): {mid_trend}
Support: ${support:,.0f} | Resistance: ${resistance:,.0f}
ATR: ${atr:,.0f}
Matched strategy: {strategy}

Return JSON:
{{
  "signal": "BUY|SELL|HOLD|WATCH",
  "confidence": 0-100,
  "reasoning": "2-3 sentence technical analysis",
  "key_factors": ["factor1", "factor2", "factor3"],
  "concerns": ["concern1", "concern2", "concern3"]
}}"""
    ),
])


def run(state: AgentState) -> dict:
    """
    Technical Analyst node — runs in parallel with risk and macro.
    Input:  state.market (MarketSnapshot)
    Output: technical_opinion (AnalystOpinion)
    """
    print("\n[Technical Analyst - GPT-4o] Analyzing...")

    m = state.market
    if not m or not m.market_data or not m.indicators:
        return {"technical_opinion": AnalystOpinion(
            analyst="technical", llm_model=settings.TECHNICAL_MODEL,
            signal="HOLD", confidence=0,
            reasoning="No market data available.",
        )}

    ind      = m.indicators
    md       = m.market_data
    strategy = m.matched_strategies[0]["title"] if m.matched_strategies else "N/A"

    try:
        chain  = _prompt | _llm | StrOutputParser()
        raw    = chain.invoke({
            "coin":            state.display_name,
            "price":           md.price_usd,
            "change_24h":      md.change_24h_pct,
            "rsi":             ind.rsi,
            "stoch_rsi":       ind.stoch_rsi,
            "stoch_rsi_signal": ind.stoch_rsi_signal,
            "ema_cross":       ind.ema_cross,
            "macd":            ind.macd_signal,
            "bb_position":     ind.bb_position,
            "vol_ratio":       ind.volume_ratio,
            "divergence":      ind.rsi_divergence,
            "macro_trend":     ind.macro_trend,
            "mid_trend":       ind.mid_trend,
            "support":         ind.nearest_support,
            "resistance":      ind.nearest_resistance,
            "atr":             ind.atr,
            "strategy":        strategy,
        })

        clean  = raw.replace("```json","").replace("```","").strip()
        data   = json.loads(clean)

        opinion = AnalystOpinion(
            analyst="technical",
            llm_model=settings.TECHNICAL_MODEL,
            signal=data.get("signal", "HOLD"),
            confidence=int(data.get("confidence", 50)),
            reasoning=data.get("reasoning", ""),
            key_factors=data.get("key_factors", []),
            concerns=data.get("concerns", []),
        )

    except Exception as e:
        print(f"  ⚠ Technical analyst failed: {e}")
        opinion = AnalystOpinion(
            analyst="technical", llm_model=settings.TECHNICAL_MODEL,
            signal="HOLD", confidence=0, reasoning=f"Error: {e}",
        )

    print(f"  ✓ Signal: {opinion.signal} ({opinion.confidence}%)")
    return {"technical_opinion": opinion}