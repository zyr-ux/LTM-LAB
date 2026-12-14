"""Gemini nodes, common eligibility gate, and deterministic validators."""
import math
from datetime import date
from agents import analyze_request, generate_reply
from state import RequestState
from tools import lookup_record


def outcome(decision: str, reason: str) -> dict:
    return {"decision": decision, "reason": reason}


def parse_day(value: str | None) -> date:
    """Parse strict YYYY-MM-DD; raise ValueError for missing or invalid values."""
    if not value:
        raise ValueError("Missing date")
    day = date.fromisoformat(value)
    if day.isoformat() != value:
        raise ValueError("Invalid date format")
    return day


def triage_and_extract(state: RequestState) -> dict:
    """Extract one structured request."""
    return {"request_analysis": analyze_request(state["request_text"])}


def check_eligibility(state: RequestState) -> dict:
    """TODO: Look up once and apply shared eligibility rules in order."""
    ...


def check_repair(state: RequestState) -> dict:
    """TODO: Apply repair rules to the already eligible record."""
    ...


def check_replacement(state: RequestState) -> dict:
    """TODO: Apply replacement rules to the already eligible record."""
    ...


def check_service_fee(state: RequestState) -> dict:
    """TODO: Apply service_fee rules to the already eligible record."""
    ...


def write_reply(state: RequestState) -> dict:
    """Draft one final reply using the Python result."""
    return {"reply": generate_reply(state["request_text"], state["request_analysis"], state["decision"], state["reason"])}
