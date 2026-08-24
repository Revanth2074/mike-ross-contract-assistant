"""
Wires the four nodes into the graph shape the problem statement asks for:

    ingest_node (SEQ)
         |
         |-- Send -> extract_node  (one per section)  --\\
         |-- Send -> risk_node     (one per section)  ---+--> summarize_node (SEQ)
         |                                              /
    (both branches dispatched from the SAME conditional edge, so they run
     in the same superstep — genuinely parallel, neither waits on the other)
"""
from functools import lru_cache
from typing import List

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from app.graph.nodes import extract_node, ingest_node, risk_node, summarize_node
from app.graph.state import GraphState


def _dispatch_parallel_branches(state: GraphState) -> List[Send]:
    """The fan-out step. For every parsed section, spawn one extract_node
    task AND one risk_node task. Because both are emitted from this single
    conditional edge, LangGraph schedules all of them in the same
    superstep — extraction and risk-flagging genuinely run in parallel,
    and risk_node never waits on extract_node's output (or vice versa),
    matching the problem statement's PAR requirement exactly."""
    sends: List[Send] = []
    for section in state["sections"]:
        payload = {
            "contract_id": state["contract_id"],
            "section_id": section["section_id"],
            "section_index": section["section_index"],
            "section_ref": section["section_ref"],
            "section_text": section["section_text"],
            "model": state.get("model"),
        }
        sends.append(Send("extract_node", payload))
        sends.append(Send("risk_node", payload))
    return sends


@lru_cache
def get_graph():
    graph = StateGraph(GraphState)

    graph.add_node("ingest_node", ingest_node)
    graph.add_node("extract_node", extract_node)
    graph.add_node("risk_node", risk_node)
    graph.add_node("summarize_node", summarize_node)

    graph.add_edge(START, "ingest_node")
    graph.add_conditional_edges("ingest_node", _dispatch_parallel_branches, ["extract_node", "risk_node"])
    graph.add_edge("extract_node", "summarize_node")
    graph.add_edge("risk_node", "summarize_node")
    graph.add_edge("summarize_node", END)

    return graph.compile()


def run_pipeline(contract_id: str, raw_text: str, model: str | None = None) -> dict:
    app = get_graph()
    initial_state: GraphState = {
        "contract_id": contract_id,
        "model": model,
        "raw_text": raw_text,
        "sections": [],
        "clause_results": [],
        "risk_results": [],
        "metadata": {},
        "clauses": [],
        "absence_flags": [],
        "risks": [],
        "risk_matrix": {},
        "confidence": {},
        "summary": {},
        "recommendation": "",
        "contract_status": "",
        "model_used": None,
        "error": None,
    }
    # Keep extraction and risk analysis parallel while staying under the
    # provider's free-tier request limit. Without this bound every section
    # launches both LLM calls at once and an ordinary contract can be rejected.
    return app.invoke(initial_state, config={"max_concurrency": 2})
