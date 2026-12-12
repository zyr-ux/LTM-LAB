"""Gemini graph nodes and deterministic business validation."""
from datetime import date, datetime
from agents import analyze_incident, generate_coordinator_reply
from state import ClaimState
from tools import lookup_transport_record


def triage_and_extract(state: ClaimState) -> dict:
    """One Gemini structured extraction call."""
    return {"incident_analysis": analyze_incident(state["incident_text"])}


def _result(record: dict, decision: str, reason: str) -> dict:
    return {"transport_record": record, "decision": decision, "reason": reason}


def _record(state: ClaimState) -> dict:
    vehicle = state["incident_analysis"].vehicle_number
    return lookup_transport_record.invoke({"vehicle_number": vehicle})


def check_late_arrival(state: ClaimState) -> dict:
    """Review missing/invalid arrivals and mismatches; otherwise 30-minute rule."""
    rec = _record(state)
    if not rec or not rec.get("scheduled_arrival") or not rec.get("actual_arrival"):
        return _result(rec, "needs_review", "Missing transport record or arrival timestamp")
    try:
        scheduled = datetime.fromisoformat(str(rec["scheduled_arrival"]))
        actual = datetime.fromisoformat(str(rec["actual_arrival"]))
        delay = (actual - scheduled).total_seconds() / 60
    except ValueError:
        return _result(rec, "needs_review", "Invalid arrival timestamp")
    reported = state["incident_analysis"].claim_value
    if abs(reported - delay) > 15:
        return _result(rec, "needs_review", "Reported delay differs from actual delay by more than 15 minutes")
    if delay <= 30:
        return _result(rec, "rejected", f"Delay {delay:.0f} minutes does not exceed 30-minute tolerance")
    return _result(rec, "approved", f"Delay {delay:.0f} minutes exceeds 30-minute tolerance")


def check_breakdown(state: ClaimState) -> dict:
    """Validate trip status, insurance validity, then repair cost threshold."""
    rec = _record(state)
    if not rec:
        return _result(rec, "needs_review", "Transport record not found")
    if str(rec.get("trip_status", "")).strip().lower() != "breakdown":
        return _result(rec, "rejected", "Trip status does not indicate breakdown")
    incident_date = state["incident_analysis"].incident_date
    insurance_date = rec.get("insurance_valid_until")
    if not incident_date or not insurance_date:
        return _result(rec, "needs_review", "Missing incident date or insurance expiry")
    try:
        incident_day = date.fromisoformat(str(incident_date))
        valid_until = date.fromisoformat(str(insurance_date))
    except ValueError:
        return _result(rec, "needs_review", "Invalid insurance or incident date")
    if valid_until < incident_day:
        return _result(rec, "needs_review", "Insurance expired before incident date")
    if state["incident_analysis"].claim_value > 25000:
        return _result(rec, "needs_review", "Repair amount exceeds INR 25,000")
    return _result(rec, "approved", "Breakdown status and insurance valid; repair amount within threshold")


def check_fuel_variance(state: ClaimState) -> dict:
    """Validate two fuel fields; excess over 5 litres is approved."""
    rec = _record(state)
    if not rec or rec.get("actual_fuel_litres") is None or rec.get("approved_fuel_litres") is None:
        return _result(rec, "needs_review", "Missing transport record or fuel quantity")
    actual = float(rec["actual_fuel_litres"])
    approved = float(rec["approved_fuel_litres"])
    excess = actual - approved
    if excess <= 5:
        return _result(rec, "rejected", f"Excess {excess:.1f} litres is within 5-litre tolerance")
    return _result(rec, "approved", f"Excess {excess:.1f} litres exceeds 5-litre tolerance")


def write_reply(state: ClaimState) -> dict:
    """One Gemini coordinator reply call."""
    return {"coordinator_reply": generate_coordinator_reply(
        state["incident_text"], state["incident_analysis"],
        state["decision"], state["reason"])}
