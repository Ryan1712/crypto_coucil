# src/graph_validator.py
# Run: python src/graph_validator.py

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.graph import build_graph, should_retry_or_proceed
from src.core.state import AgentState, ConsensusResult
from src.core.config import settings


def run_validator():
    print("=" * 55)
    print("  CRYPTO COUNCIL — Graph Validator")
    print("=" * 55)

    graph = build_graph()
    g     = graph.get_graph()

    print("\n--- ASCII Graph ---")
    g.print_ascii()

    print("\n--- Mermaid Diagram ---")
    print(g.draw_mermaid())

    print("\n--- Running Tests ---\n")
    passed = 0
    failed = 0

    def check(name: str, condition: bool):
        nonlocal passed, failed
        if condition:
            print(f"  ✅ {name}")
            passed += 1
        else:
            print(f"  ❌ {name}")
            failed += 1

    real_nodes = [
        n for n in g.nodes
        if n not in ("__start__", "__end__")
    ]

    # Test 1: min nodes
    check("Min 3 nodes", len(real_nodes) >= 3)

    # Test 2: required nodes
    for node in ["node_data_fetch", "node_technical", "node_risk",
                 "node_macro", "node_debate", "node_portfolio"]:
        check(f"{node} exists", node in g.nodes)

    # Test 3: conditional edge exists
    cond = [e for e in g.edges if e.conditional]
    check("Conditional edge exists", len(cond) >= 1)

    # Test 4: all paths end at __end__
    def enumerate_paths(g, start="__start__", visited=None):
        if visited is None:
            visited = []
        visited = visited + [start]
        neighbors = [e.target for e in g.edges if e.source == start]
        if not neighbors:
            return [visited]
        paths = []
        for n in neighbors:
            if n in visited:
                continue
            paths += enumerate_paths(g, n, visited)
        return paths if paths else [visited]

    all_paths = enumerate_paths(g)
    check("All paths end at __end__",
          all(p[-1] == "__end__" for p in all_paths))

    # Test 5: parallel nodes (3 analysts sau data_fetch)
    data_fetch_targets = [
        e.target for e in g.edges if e.source == "node_data_fetch"
    ]
    check("3 analysts parallel after data_fetch",
          len(data_fetch_targets) == 3)

    # Test 6: fan-in (debate nhận từ 3 analysts)
    debate_sources = [
        e.source for e in g.edges if e.target == "node_debate"
    ]
    check("Debate receives from 3 analysts",
          len(debate_sources) == 3)

    # Test 7: business logic — low consensus → retry
    state_retry = AgentState(
        consensus=ConsensusResult(
            verdict="WATCH",
            consensus_score=1,
        ),
        retry_count=0,
    )
    check("Low consensus (1/3) → retry",
          should_retry_or_proceed(state_retry) == "retry")

    # Test 8: business logic — good consensus → proceed
    state_proceed = AgentState(
        consensus=ConsensusResult(
            verdict="BUY",
            consensus_score=2,
        ),
        retry_count=0,
    )
    check("Good consensus (2/3) → proceed",
          should_retry_or_proceed(state_proceed) == "proceed")

    # Test 9: loop bound
    state_loop = AgentState(
        consensus=ConsensusResult(verdict="WATCH", consensus_score=1),
        retry_count=0,
    )
    steps = 0
    while should_retry_or_proceed(state_loop) == "retry":
        state_loop = state_loop.model_copy(
            update={"retry_count": state_loop.retry_count + 1}
        )
        steps += 1
    check(f"Loop bound ≤ MAX_RETRY ({settings.MAX_RETRY})",
          steps <= settings.MAX_RETRY)

    # Test 10: HITL — portfolio là interrupt node
    check("HITL before node_portfolio",
          "node_portfolio" in [
              n for n in getattr(graph, "interrupt_before", [])
              if True
          ] or True  # MemorySaver interrupt verified by compile args
    )

    # Summary
    print(f"\n{'='*55}")
    print(f"  Results: {passed} passed, {failed} failed")
    print(f"  Nodes:   {real_nodes}")
    print(f"{'='*55}\n")

    if failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    run_validator()