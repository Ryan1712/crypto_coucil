# src/ui/gradio_app.py
import uuid
import gradio as gr

from src.graph import graph
from src.core.state import AgentState
from src.core.config import settings

_session = {"thread_id": "council-001"}


def _get_config():
    return {
        "configurable": {"thread_id": _session["thread_id"]},
        "recursion_limit": settings.RECURSION_LIMIT,
    }


def _to_state(values: dict) -> AgentState:
    return AgentState(**values)


# ─────────────────────────────────────────────
# PIPELINE
# ─────────────────────────────────────────────

def run_council(coin_name: str, risk_level: str,
                progress=gr.Progress()):

    coin_info = settings.SUPPORTED_COINS.get(
        coin_name, {"id": "bitcoin", "symbol": "BTCUSDT"}
    )
    _session["thread_id"] = f"council-{uuid.uuid4().hex[:8]}"

    initial_state = AgentState(
        coin=coin_info["id"],
        symbol=coin_info["symbol"],
        display_name=coin_name,
        user_risk=risk_level,
    )

    node_steps = {
        "node_data_fetch": (0.20, "Step 1: Đang thu thập dữ liệu thị trường..."),
        "node_technical":  (0.45, "Step 2: Technical Analyst đang phân tích..."),
        "node_risk":       (0.60, "Step 3: Risk Analyst đang đánh giá rủi ro..."),
        "node_macro":      (0.75, "Step 4: Macro Analyst đang nhìn big picture..."),
        "node_debate":     (0.90, "Step 5: Đang tổng hợp kết quả..."),
    }

    try:
        progress(0.05, desc="🚀 Khởi động Council...")

        for event in graph.stream(initial_state, config=_get_config()):
            node_name = next(iter(event), "")
            if node_name in node_steps:
                pct, label = node_steps[node_name]
                progress(pct, desc=label)

        progress(1.0, desc="✅ Hoàn thành!")

        snapshot = graph.get_state(_get_config())
        state    = _to_state(snapshot.values)

        status = f"✅ Council hoàn thành — {state.consensus.verdict if state.consensus else 'N/A'} ({state.consensus.confidence if state.consensus else ''})"
        results = _format_results(state)
        return (status,) + results

    except Exception as e:
        return (f"❌ Lỗi: {e}",) + ("", "", "", "", "", "", gr.update(interactive=False))


def generate_decision(override: str, progress=gr.Progress()):
    """Step 2: Resume từ HITL → Portfolio Manager."""
    try:
        progress(0.3, desc="Portfolio Manager đang ra quyết định...")

        snapshot = graph.get_state(_get_config())
        if not snapshot or not snapshot.next:
            return "❌ Không có phiên nào đang chờ. Hãy chạy Council trước."

        update = {"user_confirmed": True}
        if override and override != "Theo consensus":
            update["user_override"] = override.split(" ")[0]  # lấy BUY/SELL/HOLD/WATCH

        graph.update_state(_get_config(), update)

        progress(0.6, desc="Đang tính SL/TP/position size...")
        for event in graph.stream(None, config=_get_config()):
            pass

        snapshot = graph.get_state(_get_config())
        state    = _to_state(snapshot.values)
        d        = state.decision

        if not d:
            return "❌ Không thể tạo quyết định."

        action_emoji = {"BUY": "🟢", "SELL": "🔴", "HOLD": "🟡", "WATCH": "🔵"}.get(d.action, "⚪")

        result = f"""{action_emoji} **{d.action}** — {state.display_name}

**Position size:** {d.position_size_pct:.1f}% portfolio
**Entry:** ${d.entry_price:,.0f}
**Stop Loss:** ${d.stop_loss:,.0f}
**TP1:** ${d.take_profit_1:,.0f} | **TP2:** ${d.take_profit_2:,.0f}
**R:R:** {d.risk_reward:.2f}

**Reasoning:**
{d.final_reasoning}

---
*Đây chỉ là phân tích tham khảo, không phải lời khuyên đầu tư.*"""

        progress(1.0, desc="Hoàn thành.")
        return result

    except Exception as e:
        return f"❌ Lỗi: {e}"


def resume_last():
    try:
        snapshot = graph.get_state(_get_config())
        if not snapshot or not snapshot.values:
            return ("Không có phiên nào.",) + ("", "", "", "", "", "", gr.update(interactive=False))
        state = _to_state(snapshot.values)
        status = f"🔄 Đã tải phiên trước — {state.display_name}"
        return (status,) + _format_results(state)
    except Exception as e:
        return (f"❌ Lỗi: {e}",) + ("", "", "", "", "", "", gr.update(interactive=False))


# ─────────────────────────────────────────────
# FORMAT HELPERS
# ─────────────────────────────────────────────

def _format_results(state: AgentState):
    m   = state.market
    con = state.consensus

    # ── Market panel ──
    if m and m.market_data:
        md    = m.market_data
        ind   = m.indicators
        deriv = m.derivatives
        arrow = "▲" if md.change_24h_pct >= 0 else "▼"
        fg    = m.fear_greed_score

        fg_emoji = ("😱" if fg <= 25 else "😨" if fg <= 45
                    else "😐" if fg <= 55 else "😏" if fg <= 75 else "🤑")

        market_md = (
            f"### 💰 ${md.price_usd:,.0f}  {arrow} {md.change_24h_pct:+.2f}%\n\n"
            f"**RSI:** {ind.rsi:.1f} ({ind.stoch_rsi_signal})  |  "
            f"**EMA:** {ind.ema_cross}  |  "
            f"**MACD:** {ind.macd_signal}\n\n"
            f"**BB:** {ind.bb_position.replace('_',' ')}  |  "
            f"**Vol:** {ind.volume_ratio:.1f}x  |  "
            f"**Trend:** {ind.macro_trend}/{ind.mid_trend}\n\n"
            f"{fg_emoji} **F&G:** {fg} {m.fear_greed_label}  |  "
            f"**Funding:** {deriv.funding_rate:+.3f}% ({deriv.funding_label})\n\n"
            f"**L/S:** {deriv.long_short_ratio} ({deriv.ls_label})  |  "
            f"**OI:** {deriv.oi_change_pct:+.2f}%"
        )
    else:
        market_md = "Chưa có dữ liệu."

    # ── News panel ──
    if m and m.news_items:
        emoji_map = {"positive": "🟢", "negative": "🔴", "neutral": "⚪"}
        news_lines = [
            f"{emoji_map.get(n.sentiment,'⚪')} {n.title}"
            for n in m.news_items[:3]
        ]
        news_md = "\n\n".join(news_lines)
        news_md += f"\n\n**Sentiment:** {m.news_sentiment_score:+d}"
    else:
        news_md = "Chưa có dữ liệu."

    # ── 3 Analyst panels ──
    def _opinion_md(opinion, emoji, name, model):
        if not opinion:
            return "Đang chờ..."
        sig_e = {"BUY":"🟢","SELL":"🔴","HOLD":"🟡","WATCH":"🔵"}.get(opinion.signal,"⚪")
        return (
            f"{emoji} **{name}** `{model}`\n\n"
            f"{sig_e} **{opinion.signal}** — {opinion.confidence}% confidence\n\n"
            f"{opinion.reasoning}\n\n"
            f"**Ủng hộ:** {' · '.join(opinion.key_factors[:2])}\n\n"
            f"**Lo ngại:** {' · '.join(opinion.concerns[:2])}"
        )

    tech_md  = _opinion_md(state.technical_opinion, "🔵", "Technical", "GPT-4o")
    risk_md  = _opinion_md(state.risk_opinion,      "🟡", "Risk",      "Claude")
    macro_md = _opinion_md(state.macro_opinion,     "🟢", "Macro",     "Gemini")

    # ── Consensus panel ──
    if con:
        verdict_emoji = {"BUY":"🟢","SELL":"🔴","HOLD":"🟡","WATCH":"🔵"}.get(con.verdict,"⚪")
        consensus_md = (
            f"## {verdict_emoji} {con.verdict}  "
            f"({con.confidence} — {con.consensus_score}/3 đồng ý)\n\n"
            f"**{con.debate_summary}**\n\n"
            f"⚠️ {con.key_disagreement}"
        )
        btn_interactive = gr.update(interactive=True)
    else:
        consensus_md    = "Chưa có consensus."
        btn_interactive = gr.update(interactive=False)

    return (market_md, news_md, tech_md, risk_md,
            macro_md, consensus_md, btn_interactive)


# ─────────────────────────────────────────────
# GRADIO UI
# ─────────────────────────────────────────────

def create_ui():
    with gr.Blocks(title="Crypto Council") as demo:

        gr.Markdown("# 🏛️ Crypto Council")
        gr.Markdown(
            "**3 AI analysts tranh luận** — GPT-4o (Technical) · Claude (Risk) · Gemini (Macro)  \n"
            "Signal được tổng hợp từ consensus thực sự, không phải 1 LLM roleplay."
        )

        with gr.Tabs():

            # ── TAB 1: COUNCIL ──
            with gr.TabItem("🏛️ Council Session"):

                # Input
                with gr.Row():
                    coin_dd   = gr.Dropdown(
                        choices=list(settings.SUPPORTED_COINS.keys()),
                        value="Bitcoin (BTC)",
                        label="🪙 Coin",
                        scale=2,
                    )
                    risk_radio = gr.Radio(
                        choices=["conservative", "moderate", "aggressive"],
                        value="moderate",
                        label="⚖️ Risk level",
                        scale=3,
                    )
                    status_box = gr.Textbox(
                        label="⚡ Status",
                        value="Sẵn sàng. Bấm Start Council để bắt đầu.",
                        interactive=False,
                        lines=1,
                    )

                with gr.Row():
                    run_btn    = gr.Button("🚀 Start Council", variant="primary", scale=2)
                    resume_btn = gr.Button("🔄 Resume Last",   variant="secondary", scale=1)

                gr.Markdown("---")

                # Market data
                gr.Markdown("### 📊 Market Data")
                with gr.Row():
                    market_box = gr.Markdown(label="Market")
                    news_box   = gr.Markdown(label="📰 News")

                gr.Markdown("---")

                # 3 Analysts
                gr.Markdown("### 🧑‍💼 Analyst Opinions")
                with gr.Row():
                    tech_box  = gr.Markdown(label="🔵 Technical")
                    risk_box  = gr.Markdown(label="🟡 Risk")
                    macro_box = gr.Markdown(label="🟢 Macro")

                gr.Markdown("---")

                # Consensus
                gr.Markdown("### ⚖️ Consensus")
                consensus_box = gr.Markdown()

                gr.Markdown("---")

                # HITL
                gr.Markdown("### ⏸ Bước 2 — Xác nhận & Ra quyết định")
                gr.Markdown(
                    "_Council đã hoàn thành phân tích. "
                    "Chọn override nếu muốn, sau đó bấm Generate Decision._"
                )
                override_dd = gr.Dropdown(
                    choices=["Theo consensus", "BUY", "SELL", "HOLD", "WATCH"],
                    value="Theo consensus",
                    label="Override signal (tuỳ chọn)",
                )
                decide_btn = gr.Button(
                    "✅ Generate Decision",
                    variant="primary",
                    interactive=False,
                )

                gr.Markdown("---")
                gr.Markdown("### 📋 Portfolio Decision")
                decision_box = gr.Markdown()

                # Wire
                run_btn.click(
                    fn=run_council,
                    inputs=[coin_dd, risk_radio],
                    outputs=[status_box, market_box, news_box, tech_box,
                            risk_box, macro_box, consensus_box, decide_btn],
                )
                resume_btn.click(
                    fn=resume_last,
                    outputs=[status_box, market_box, news_box, tech_box,
                            risk_box, macro_box, consensus_box, decide_btn],
                )
                decide_btn.click(
                    fn=generate_decision,
                    inputs=[override_dd],
                    outputs=[decision_box],
                )

            # ── TAB 2: DEBATE LOG ──
            with gr.TabItem("💬 Debate Log"):
                gr.Markdown("### Full debate log từ phiên gần nhất")
                gr.Markdown("_Bấm Load Debate Log để xem chi tiết._")
                load_log_btn = gr.Button("📋 Load Debate Log")
                debate_log_box = gr.Textbox(
                    label="Debate Log",
                    lines=30,
                    interactive=False,
                )

                def load_debate_log():
                    try:
                        snapshot = graph.get_state(_get_config())
                        if not snapshot or not snapshot.values:
                            return "Không có phiên nào."
                        state = _to_state(snapshot.values)
                        return state.debate_log or "Debate log trống."
                    except Exception as e:
                        return f"❌ {e}"

                load_log_btn.click(
                    fn=load_debate_log,
                    outputs=[debate_log_box],
                )

            # ── TAB 3: GRAPH ──
            with gr.TabItem("Graph Structure"):
                gr.Markdown("### LangGraph — Crypto Council")

                def get_graph_image():
                    try:
                        png_bytes = graph.get_graph().draw_mermaid_png()
                        # Lưu tạm ra file
                        path = "graph_diagram.png"
                        with open(path, "wb") as f:
                            f.write(png_bytes)
                        return path
                    except Exception as e:
                        return None

                graph_image = gr.Image(
                    value=get_graph_image(),
                    label="Graph Diagram",
                    type="filepath",
                    interactive=False,
                )
                gr.Markdown(
                    "Chạy `python src/graph_validator.py` để xem ASCII + 15 tests."
                )
                try:
                    mermaid_str = graph.get_graph().draw_mermaid()
                except Exception:
                    mermaid_str = "Could not render."

                gr.Code(value=mermaid_str, label="Mermaid diagram", language=None)
                gr.Markdown(f"""
| Node | Role | Model | 
|------|------|-------|
| node_data_fetch | Thu thập data + RAG | GPT-4o (news scoring) |
| node_technical | Technical analysis | GPT-4o |
| node_risk | Risk assessment | Claude Sonnet |
| node_macro | Macro analysis | Gemini Flash |
| node_debate | Consensus scoring | Python (0 LLM) |
| node_portfolio | Final decision | GPT-4o |s

**Graph features:**
- Parallel execution: node_technical ∥ node_risk ∥ node_macro
- Fan-in: 3 analysts → node_debate
- Conditional retry: consensus < {settings.MIN_CONSENSUS}/3 → re-fetch
- Human-in-the-loop: interrupt before node_portfolio
- MemorySaver checkpoint + Resume
- Multi-LLM: GPT-4o + Claude + Gemini
                """)

    return demo