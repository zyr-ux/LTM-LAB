"""LangGraph routing and graph construction. Complete both functions."""
from langgraph.graph import END, START, StateGraph
from state import ClaimState
from nodes import (
    triage_and_extract, check_late_arrival,
    check_breakdown, check_fuel_variance, write_reply,
)


def route_by_type(state: ClaimState) -> str:
    """Return exactly one: check_late_arrival, check_breakdown, check_fuel_variance."""
    # TODO: Read the Pydantic incident_type from state["incident_analysis"].
    # Map late_arrival/breakdown/fuel_variance to their check_* node names.
    mapping = {
        'late_arrival' : 'check_late_arrival',
        'breakdown' : 'check_breakdown',
        'fuel_variance' : 'check_fuel_variance'
    }

    return mapping[state['incident_analysis'].incident_type]
    raise NotImplementedError("Complete graph routing")


def build_workflow():
    """Return the compiled StateGraph: triage -> one validator -> reply -> END."""
    # TODO: Add nodes, START->triage, conditional branches, validator->reply,
    # EACH validation node -> write_reply, then write_reply->END;
    # compile and return the graph. See instructions Section 8.

    workflow = StateGraph(ClaimState)

    workflow.add_node("triage_and_extract",triage_and_extract)
    workflow.add_node("check_late_arrival",check_late_arrival)
    workflow.add_node("check_breakdown",check_breakdown)
    workflow.add_node("check_fuel_variance",check_fuel_variance)
    workflow.add_node("write_reply", write_reply)

    workflow.add_edge(START,'triage_and_extract')
    workflow.add_conditional_edges('triage_and_extract',route_by_type,
                    {name:name for name in ('check_late_arrival','check_breakdown','check_fuel_variance')})
    
    for name in ('check_late_arrival','check_breakdown','check_fuel_variance'):
        workflow.add_edge(name,'write_reply')

    workflow.add_edge('write_reply',END)

    return workflow.compile()
    
    raise NotImplementedError("Complete LangGraph wiring")
