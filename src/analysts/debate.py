# src/analysts/debate.py
#
# Debate Node — Pure Python, 0 LLM
# Tổng hợp 3 opinions, tính consensus, build debate log

from src.core.state import AgentState, ConsensusResult


def run(state: AgentState) -> dict:
    """
    Debate node: so sánh 3 analyst opinions → ConsensusResult + debate_log.
    Input:  technical_opinion, risk_opinion, macro_opinion
    Output: consensus, debate_log
    """
    print("\n[Debate] Comparing analyst opinions...")

    tech  = state.technical_opinion
    risk  = state.risk_opinion
    macro = state.macro_opinion

    if not tech or not risk or not macro:
        return {
            "consensus": ConsensusResult(
                verdict="HOLD", consensus_score=0,
                confidence="LOW",
                debate_summary="Incomplete analyst data.",
            ),
            "debate_log": "Error: one or more analysts did not respond.",
        }

    opinions = [tech, risk, macro]
    signals  = [o.signal for o in opinions]

    print(f"  Kỹ thuật: {tech.signal} ({tech.confidence}%)")
    print(f"  Rủi ro:   {risk.signal} ({risk.confidence}%)")
    print(f"  Vĩ mô:    {macro.signal} ({macro.confidence}%)")

    # ── Tính consensus ──
    signal_counts = {}
    for s in signals:
        signal_counts[s] = signal_counts.get(s, 0) + 1

    # Tìm signal được vote nhiều nhất
    verdict = max(signal_counts, key=signal_counts.get)
    consensus_score = signal_counts[verdict]

    # Nếu 3 signal khác nhau hoàn toàn → WATCH
    if len(signal_counts) == 3:
        verdict = "WATCH"
        consensus_score = 1

    # Confidence level
    if consensus_score == 3:
        confidence = "HIGH"
    elif consensus_score == 2:
        confidence = "MEDIUM"
    else:
        confidence = "LOW"

    # ── Tìm điểm đồng ý ──
    all_factors = tech.key_factors + risk.key_factors + macro.key_factors
    factor_counts = {}
    for f in all_factors:
        # Simple dedup by first 30 chars
        key = f[:30].lower()
        factor_counts[key] = factor_counts.get(key, 0) + 1

    agree_on = [
        f for f, count in factor_counts.items()
        if count >= 2
    ][:3]

    # ── Tìm điểm bất đồng ──
    dissenting = [o for o in opinions if o.signal != verdict]
    if dissenting:
        dissenter = dissenting[0]
        key_disagreement = (
            f"{dissenter.analyst.capitalize()} ({dissenter.llm_model}) "
            f"signals {dissenter.signal}: {dissenter.concerns[0] if dissenter.concerns else 'no specific concern stated'}"
        )
    else:
        key_disagreement = "All analysts agree."

    # ── Debate summary ──
    debate_summary = (
        f"Technical ({tech.signal} {tech.confidence}%) + "
        f"Risk ({risk.signal} {risk.confidence}%) + "
        f"Macro ({macro.signal} {macro.confidence}%) → "
        f"Verdict: {verdict} [{confidence} confidence, {consensus_score}/3]"
    )

    # ── Build full debate log ──
    debate_log = _build_debate_log(state, verdict, consensus_score, confidence,
                                   key_disagreement)

    consensus = ConsensusResult(
        verdict=verdict,
        consensus_score=consensus_score,
        confidence=confidence,
        agree_on=agree_on,
        key_disagreement=key_disagreement,
        debate_summary=debate_summary,
    )

    print(f"  ✓ Verdict: {verdict} ({confidence}, {consensus_score}/3)")
    return {"consensus": consensus, "debate_log": debate_log}


def _build_debate_log(state: AgentState, verdict: str,
                      score: int, confidence: str,
                      disagreement: str) -> str:
    tech  = state.technical_opinion
    risk  = state.risk_opinion
    macro = state.macro_opinion
    coin  = state.display_name

    lines = [
        f"{'='*55}",
        f"  CRYPTO COUNCIL DEBATE — {coin}",
        f"{'='*55}",
        "",
        f"🔵 TECHNICAL ANALYST (GPT-4o)",
        f"   Signal: {tech.signal} | Confidence: {tech.confidence}%",
        f"   {tech.reasoning}",
        f"   Key factors: {', '.join(tech.key_factors)}",
        f"   Concerns: {', '.join(tech.concerns)}",
        "",
        f"🟡 RISK ANALYST (Claude)",
        f"   Signal: {risk.signal} | Confidence: {risk.confidence}%",
        f"   {risk.reasoning}",
        f"   Key factors: {', '.join(risk.key_factors)}",
        f"   Concerns: {', '.join(risk.concerns)}",
        "",
        f"🟢 MACRO ANALYST (Gemini)",
        f"   Signal: {macro.signal} | Confidence: {macro.confidence}%",
        f"   {macro.reasoning}",
        f"   Key factors: {', '.join(macro.key_factors)}",
        f"   Concerns: {', '.join(macro.concerns)}",
        "",
        f"{'─'*55}",
        f"⚖️  CONSENSUS: {verdict} ({confidence} — {score}/3 agree)",
        f"   Disagreement: {disagreement}",
        f"{'='*55}",
    ]
    return "\n".join(lines)