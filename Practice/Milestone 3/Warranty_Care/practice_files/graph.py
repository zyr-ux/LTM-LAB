"""LangGraph routing and workflow construction."""
from langgraph.graph import START, END, StateGraph
from state import RequestState
from nodes import (
    triage_and_extract,
    check_eligibility,
    check_repair,
    check_replacement,
    check_service_fee,
    write_reply,
)


def route_request(state: RequestState) -> str:
    """TODO: Skip branch validation if common eligibility did not pass."""
    ...


def build_workflow():
    """TODO: Build and compile the graph, including eligibility bypass."""
    ...
