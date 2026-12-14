"""LangGraph nodes. Candidate implements only the three validation branches."""
from agents import analyze_incident, generate_coordinator_reply
from state import ClaimState
from tools import lookup_transport_record


def triage_and_extract(state: ClaimState) -> dict:
    """Prewritten: Gemini call 1, returning incident_analysis update."""
    analysis = analyze_incident(state["incident_text"])
    return {"incident_analysis": analysis}


def check_late_arrival(state: ClaimState) -> dict:
    """Late arrival: missing data, >15 minute mismatch, then 30 minute threshold.

    Return {'transport_record': dict, 'decision': str, 'reason': str}.
    """
    # TODO: Read vehicle_number and claim_value from state["incident_analysis"].
    # See instructions Section 7 for the Pydantic state object and tool call.
    # If record, required arrival, or valid arrival date is missing: needs_review.
    # If abs(claim_value - actual_delay_minutes) > 15: needs_review.
    # Else actual delay <= 30: rejected; > 30: approved.
    raise NotImplementedError("Complete late-arrival rules")


def check_breakdown(state: ClaimState) -> dict:
    """Breakdown: missing record, status, insurance, then INR 25,000 threshold.

    Return {'transport_record': dict, 'decision': str, 'reason': str}.
    """
    # TODO: Read incident_date from state["incident_analysis"].
    # Parse incident/insurance dates safely (invalid -> needs_review).
    # Missing record => needs_review; non-breakdown status => rejected;
    # missing/expired insurance => needs_review; claim > 25000 => needs_review;
    # otherwise approved.
    raise NotImplementedError("Complete breakdown rules")


def check_fuel_variance(state: ClaimState) -> dict:
    """Fuel: missing record or fuel fields, then excess fuel over 5 litres.

    Return {'transport_record': dict, 'decision': str, 'reason': str}.
    """
    # TODO: Missing record/fuel => needs_review; excess <= 5 rejected;
    # excess > 5 approved. Do not add distance deviation rules.
    raise NotImplementedError("Complete fuel-variance rules")


def write_reply(state: ClaimState) -> dict:
    """Prewritten: Gemini call 2 after deterministic validation."""
    return {"coordinator_reply": generate_coordinator_reply(
        state["incident_text"], state["incident_analysis"],
        state["decision"], state["reason"],
    )}
