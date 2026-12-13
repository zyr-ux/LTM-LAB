"""LangGraph nodes. Candidate implements only the three validation branches."""
from agents import analyze_incident, generate_coordinator_reply
from state import ClaimState
from tools import lookup_transport_record
from datetime import datetime,date


def triage_and_extract(state: ClaimState) -> dict:
    """Prewritten: Gemini call 1, returning incident_analysis update."""
    analysis = analyze_incident(state["incident_text"])
    return {"incident_analysis": analysis}


def check_late_arrival(state: ClaimState) -> dict:
    "Given In Question"
    analysis = state["incident_analysis"] 
    vehicle_number = analysis.vehicle_number 
    claim_value = analysis.claim_value
    record = lookup_transport_record.invoke({"vehicle_number": vehicle_number})
    try:
        actual=datetime.fromisoformat(record["actual_arrival"])
        scheduled=datetime.fromisoformat(record["scheduled_arrival"])
        delay_minutes = (actual - scheduled).total_seconds() / 60. 

        if abs(claim_value - delay_minutes) > 15:
            dec="needs_review"
            reason="Delay mismatch > 15 min"
        elif delay_minutes<=30:
            dec="rejected"
            reason="Delay <= 30 min"
        else:
            dec="approved"
            reason="Delay > 30 min"
    
    except:
        return {'transport_record':record, 'decision': "needs_review", 'reason': "Invalid arrival timestamp"}
                
    return {'transport_record':record, 'decision': dec, 'reason': reason}
        

def check_breakdown(state: ClaimState) -> dict:
    "Given In Question"
    analysis = state["incident_analysis"] 
    vehicle_number = analysis.vehicle_number 
    claim_value = analysis.claim_value 
    incident_date = analysis.incident_date 
    record = lookup_transport_record.invoke({"vehicle_number": vehicle_number})

    dec="needs_review"

    if not record or not incident_date or not record["insurance_valid_until"]:
        return {'transport_record':record, 'decision': dec, 'reason': "Missing record or dates"}

    if not record["trip_status"] or record["trip_status"] != "breakdown":
        return {'transport_record':record, 'decision': "rejected", 'reason': "Not a breakdown"}

    try:
        incident_day=date.fromisoformat(str(incident_date))
        valid_until =date.fromisoformat(str(record["insurance_valid_until"]))

        if valid_until < incident_day:
            dec=dec
            reason="Insurance expired"
        elif claim_value>25000:
            dec=dec
            reason="Claim > 25000"
        else:
            dec="approved"
            reason="Valid breakdown claim"
        
    except:
        return {'transport_record':record, 'decision': dec, 'reason': "Invalid date"}
        
    return {'transport_record':record, 'decision': dec, 'reason': reason}
    

def check_fuel_variance(state: ClaimState) -> dict:
    "Given In Question"
    analysis = state["incident_analysis"] 
    vehicle_number = analysis.vehicle_number 
    claim_value = analysis.claim_value 
    incident_date = analysis.incident_date 
    record = lookup_transport_record.invoke({"vehicle_number": vehicle_number})
    dec="needs_review"

    if not record or record["actual_fuel_litres"] is None or record["approved_fuel_litres"] is None:
        return {'transport_record':record, 'decision': dec, 'reason': "Missing fuel data"}

    excess_litres = record["actual_fuel_litres"] - record["approved_fuel_litres"]

    if excess_litres<=5:
        dec="rejected"
        reason="Excess <= 5L"
    else:
        dec="approved"
        reason="Excess > 5L"
    return {'transport_record':record, 'decision': dec, 'reason': reason}
        

def write_reply(state: ClaimState) -> dict:
    """Prewritten: Gemini call 2 after deterministic validation."""
    return {"coordinator_reply": generate_coordinator_reply(
        state["incident_text"], state["incident_analysis"],
        state["decision"], state["reason"],
    )}
