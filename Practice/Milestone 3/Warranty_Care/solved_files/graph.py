# ========================================================================
# QUESTION 1 OF 1 — WarrantyCare — Consumer Product Warranty Requests
# This question is answered across 4 file(s): project_files/agents.py, project_files/tools.py, project_files/nodes.py, project_files/graph.py
# You are editing project_files/graph.py. Save every file you change (Ctrl/Cmd + S) before Run Test.
# Code left in another question's files is NOT counted for this question.
# ========================================================================

from langgraph.graph import START, END, StateGraph
from state import RequestState
from nodes import triage_and_extract, check_eligibility, check_repair, check_replacement, check_service_fee, write_reply

def route_request(state: RequestState) -> str:
    """TODO: Skip branch validation if common eligibility did not pass."""

    if state['decision'] != 'eligible':
        return 'write_reply'
    
    mapping = {
        'repair':'check_repair',
        'replacement':'check_replacement',
        'service_fee':'check_service_fee'
    }

    return mapping[state['request_analysis'].request_type]
    ...

def build_workflow():
    """TODO: Build and compile the graph, including eligibility bypass."""

    workflow = StateGraph(RequestState)

    workflow.add_node('triage_and_extract',triage_and_extract)
    workflow.add_node('check_eligibility',check_eligibility)
    workflow.add_node('check_repair',check_repair)
    workflow.add_node('check_replacement',check_replacement)
    workflow.add_node('check_service_fee',check_service_fee)
    workflow.add_node('write_reply',write_reply)

    workflow.add_edge(START,'triage_and_extract')
    workflow.add_edge('triage_and_extract','check_eligibility')

    workflow.add_conditional_edges('check_eligibility',route_request,
                    {name:name for name in ('check_repair','check_replacement','check_service_fee','write_reply')})
    
    for name in ('check_repair','check_replacement','check_service_fee'):
        workflow.add_edge(name,'write_reply')
    
    workflow.add_edge('write_reply',END)

    return workflow.compile()
    ...
