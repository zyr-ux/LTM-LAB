"""LangGraph conditional orchestration: one of three deterministic branches."""
from langgraph.graph import START, END, StateGraph
from state import ClaimState
from nodes import (
    triage_and_extract, check_late_arrival, check_breakdown,
    check_fuel_variance, write_reply,
)


def route_by_type(state: ClaimState) -> str:
    """Select exactly the validation node for the extracted incident type."""
    mapping = {
        "late_arrival": "check_late_arrival",
        "breakdown": "check_breakdown",
        "fuel_variance": "check_fuel_variance",
    }
    return mapping[state["incident_analysis"].incident_type]


def build_workflow():
    """Compile START → Gemini extraction → selected validator → Gemini reply → END."""
    workflow = StateGraph(ClaimState)

    workflow.add_node("triage_and_extract", triage_and_extract)
    workflow.add_node("check_late_arrival", check_late_arrival)
    workflow.add_node("check_breakdown", check_breakdown)
    workflow.add_node("check_fuel_variance", check_fuel_variance)
    workflow.add_node("write_reply", write_reply)
    workflow.add_edge(START, "triage_and_extract")
    
    branch_nodes = ("check_late_arrival", "check_breakdown", "check_fuel_variance")
    branch_map = {}
    
    for name in branch_nodes:
        branch_map[name] = name
    
    workflow.add_conditional_edges("triage_and_extract", route_by_type, branch_map)
    
    for name in branch_nodes:
        workflow.add_edge(name, "write_reply")
    
    workflow.add_edge("write_reply", END)
    
    return workflow.compile()
