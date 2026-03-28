# src/graph.py
from langgraph.graph import StateGraph, END, START
from langgraph.checkpoint.memory import MemorySaver

from src.core.config import settings
from src.core.state import AgentState
from src.analysts import (
    data_fetch,
    technical,
    risk,
    macro,
    debate,
    portfolio,
)


# ─────────────────────────────────────────────
# CONDITIONAL EDGE
# ─────────────────────────────────────────────

def should_retry_or_proceed(state: AgentState) -> str:
    """
    Sau debate node:
    - Consensus thấp (< MIN_CONSENSUS) AND retry còn → retry data_fetch
    - Else → proceed đến HITL + portfolio
    """
    con = state.consensus
    if con is None:
        return "proceed"

    low_consensus  = con.consensus_score < settings.MIN_CONSENSUS
    retry_allowed  = state.retry_count < settings.MAX_RETRY

    if low_consensus and retry_allowed:
        print(f"  ↩ Đồng thuận {con.consensus_score}/3 < {settings.MIN_CONSENSUS} "
            f"— thử lại (lần {state.retry_count}/{settings.MAX_RETRY})")
        return "retry"

    return "proceed"


# ─────────────────────────────────────────────
# BUILD GRAPH
# ─────────────────────────────────────────────

def build_graph():
    builder = StateGraph(AgentState)

    # ── Register nodes ──
    builder.add_node("node_data_fetch",  data_fetch.run)
    builder.add_node("node_technical",   technical.run)
    builder.add_node("node_risk",        risk.run)
    builder.add_node("node_macro",       macro.run)
    builder.add_node("node_debate",      debate.run)
    builder.add_node("node_portfolio",   portfolio.run)

    # ── Entry point ──
    builder.add_edge(START, "node_data_fetch")

    # ── Fan-out: data_fetch → 3 analysts parallel ──
    builder.add_edge("node_data_fetch", "node_technical")
    builder.add_edge("node_data_fetch", "node_risk")
    builder.add_edge("node_data_fetch", "node_macro")

    # ── Fan-in: 3 analysts → debate ──
    builder.add_edge("node_technical", "node_debate")
    builder.add_edge("node_risk",      "node_debate")
    builder.add_edge("node_macro",     "node_debate")

    # ── Conditional edge sau debate ──
    builder.add_conditional_edges(
        "node_debate",
        should_retry_or_proceed,
        {
            "retry":   "node_data_fetch",   # loop back
            "proceed": "node_portfolio",    # HITL breakpoint ở đây
        },
    )

    # ── Final edge ──
    builder.add_edge("node_portfolio", END)

    # ── Compile ──
    memory = MemorySaver()
    graph  = builder.compile(
        checkpointer=memory,
        interrupt_before=["node_portfolio"],
    )

    return graph


# Singleton
graph = build_graph()


# ─────────────────────────────────────────────
# VERIFY KHI CHẠY TRỰC TIẾP
# ─────────────────────────────────────────────
if __name__ == "__main__":
    print("Building graph...")
    g = build_graph()
    print("\n=== ASCII ===")
    g.get_graph().print_ascii()
    print("\n=== Mermaid ===")
    print(g.get_graph().draw_mermaid())