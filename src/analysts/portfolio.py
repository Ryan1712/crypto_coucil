# src/analysts/portfolio.py
#
# Portfolio Manager — GPT-4o
# Đọc toàn bộ debate → ra quyết định cuối + position sizing

import json
import re
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from src.core.config import settings
from src.core.state import AgentState, PortfolioDecision

_llm = ChatOpenAI(
    model=settings.PORTFOLIO_MODEL,
    temperature=0.2,
    api_key=settings.OPENAI_API_KEY,
)

_prompt = ChatPromptTemplate.from_messages([
    (
        "system",
        "QUAN TRỌNG: Trả lời bằng tiếng Việt cho final_reasoning.\n\n"
        "Bạn là portfolio manager. Nhiệm vụ: ra quyết định CỤ THỂ với số liệu. "
        "Nếu HOLD → phải nói rõ: chờ điều kiện gì mới vào? giá bao nhiêu? "
        "Nếu BUY → entry cụ thể, SL cụ thể, TP cụ thể, size bao nhiêu %. "
        "Nếu WATCH → bắt buộc nói: "
        "(1) Điều kiện trigger để vào lệnh là gì (giá bao nhiêu, indicator nào confirm), "
        "(2) Invalidation là gì (nếu BTC phá level nào thì không mua nữa). "
        "final_reasoning phải có 2 phần: LÝ DO WATCH + ĐIỀU KIỆN VÀO LỆNH."
        "KHÔNG được dùng câu chung chung như 'cần thận trọng' hay 'theo dõi thêm'. "
        "Mỗi quyết định phải có: trigger cụ thể, invalidation cụ thể."
    ),
    (
        "human",
        """Đưa ra quyết định cuối cùng cho {coin} BẰNG TIẾNG VIỆT.

ANALYST CONSENSUS:
Verdict: {verdict} | Confidence: {confidence} | Score: {score}/3
{debate_log}

MARKET LEVELS:
Current price: ${price:,.0f}
Support: ${support:,.0f}
Resistance: ${resistance:,.0f}
ATR: ${atr:,.0f}

USER RISK PROFILE: {user_risk}

Position sizing rules:
- conservative: BUY HIGH=5%, BUY MEDIUM=3%, SELL HIGH=5%
- moderate:     BUY HIGH=10%, BUY MEDIUM=6%, SELL HIGH=8%
- aggressive:   BUY HIGH=15%, BUY MEDIUM=10%, SELL HIGH=12%
- HOLD/WATCH always = 0% (no position)

SL = support - (1.5 x ATR)
TP1 = resistance
TP2 = resistance + (2 x ATR)

Return JSON:
{{
  "action": "BUY|SELL|HOLD|WATCH",
  "position_size_pct": 0.0-15.0,
  "entry_price": price,
  "stop_loss": calculated_sl,
  "take_profit_1": calculated_tp1,
  "take_profit_2": calculated_tp2,
  "risk_reward": calculated_rr,
  "final_reasoning": "2-3 sentence summary of decision"
}}"""
    ),
])


def run(state: AgentState) -> dict:
    """
    Portfolio Manager node — runs after HITL approval.
    Input:  full state (market + 3 opinions + consensus + user_risk)
    Output: decision (PortfolioDecision)
    """
    print("\n[Portfolio Manager - GPT-4o] Making final decision...")

    m   = state.market
    con = state.consensus

    if not m or not con:
        return {"decision": PortfolioDecision(
            action="HOLD", final_reasoning="Insufficient data."
        )}

    ind = m.indicators
    md  = m.market_data

    # User override takes priority
    verdict = state.user_override if state.user_override else con.verdict

    try:
        chain = _prompt | _llm | StrOutputParser()
        raw   = chain.invoke({
            "coin":       state.display_name,
            "verdict":    verdict,
            "confidence": con.confidence,
            "score":      con.consensus_score,
            "debate_log": state.debate_log,
            "price":      md.price_usd,
            "support":    ind.nearest_support if ind else md.price_usd * 0.97,
            "resistance": ind.nearest_resistance if ind else md.price_usd * 1.03,
            "atr":        ind.atr if ind else md.price_usd * 0.01,
            "user_risk":  state.user_risk,
        })

        clean = raw.replace("```json","").replace("```","").strip()
        clean = re.sub(r'//.*', '', clean)
        clean = re.sub(r',\s*([}\]])', r'\1', clean)
        data  = json.loads(clean)

        decision = PortfolioDecision(
            action=data.get("action", "HOLD"),
            position_size_pct=float(data.get("position_size_pct") or 0.0),
            entry_price=float(data.get("entry_price") or md.price_usd),
            stop_loss=float(data.get("stop_loss") or 0.0),
            take_profit_1=float(data.get("take_profit_1") or 0.0),
            take_profit_2=float(data.get("take_profit_2") or 0.0),
            risk_reward=float(data.get("risk_reward") or 0.0),
            final_reasoning=data.get("final_reasoning", ""),
        )

    except Exception as e:
        print(f"  ⚠ Portfolio manager failed: {e}")
        decision = PortfolioDecision(
            action="HOLD",
            final_reasoning=f"Decision engine error: {e}",
        )

    print(f"  ✓ Action: {decision.action} | Size: {decision.position_size_pct}%")
    print(f"  ✓ SL: ${decision.stop_loss:,.0f} | TP1: ${decision.take_profit_1:,.0f} | R:R: {decision.risk_reward}")
    return {"decision": decision}