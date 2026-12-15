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
    """Late arrival: missing data, >15 minute mismatch, then 30 minute threshold.

    Return {'transport_record': dict, 'decision': str, 'reason': str}.
    """
    # TODO: Read vehicle_number and claim_value from state["incident_analysis"].
    # See instructions Section 7 for the Pydantic state object and tool call.
    # If record, required arrival, or valid arrival date is missing: needs_review.
    # If abs(claim_value - actual_delay_minutes) > 15: needs_review.
    # Else actual delay <= 30: rejected; > 30: approved.

    analysis = state["incident_analysis"]
    vehicle_number = analysis.vehicle_number
    claim_value = analysis.claim_value
    incident_date = analysis.incident_date
    record = lookup_transport_record.invoke({"vehicle_number": vehicle_number})

    try:
        actual_arrival = datetime.fromisoformat(str(record['actual_arrival']))
        scheduled_arrival = datetime.fromisoformat(str(record['scheduled_arrival']))

        delay_minutes = (actual_arrival-scheduled_arrival).total_seconds()/60

        if abs(claim_value-delay_minutes) > 15 :
            dec = 'needs_review'
            reason = 'less than 15 mins'
        elif delay_minutes <= 30:
            dec = 'rejected'
            reason = 'delay greater than or equal to 30 mins'
        else:
            dec = 'approved'
            reason = 'all checks passed'

    except:
        return {'transport_record':record,'decision':'needs_review','reason':'invalid_datetime'}
    
    return {'transport_record':record,'decision':dec,'reason':reason}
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

    analysis = state["incident_analysis"]
    vehicle_number = analysis.vehicle_number
    claim_value = analysis.claim_value
    incident_date = analysis.incident_date
    record = lookup_transport_record.invoke({"vehicle_number": vehicle_number})

    dec = 'needs_review'
    if not record:
        reason = 'missing record'

    elif record['trip_status'] != 'breakdown':
        dec = 'rejected'
        reason = 'Not a breakdown'

    elif not incident_date or not record['insurance_valid_until']:
        reason = 'date blank'
    
    else:
        try:
            incident_date = date.fromisoformat(str(incident_date))
            valid_until = date.fromisoformat(str(record['insurance_valid_until']))
            if valid_until < incident_date:
                reason = 'valid date is less than incident date'
            
            elif claim_value > 25000:
                reason = 'claim greater than 25000'
            else:
                dec = 'approved'
                reason = 'greater than 25000'

        except:
            reason = 'invalid insurance or incident date'

    return {'transport_record':record,'decision':dec,'reason':reason}

    raise NotImplementedError("Complete breakdown rules")


def check_fuel_variance(state: ClaimState) -> dict:
    """Fuel: missing record or fuel fields, then excess fuel over 5 litres.

    Return {'transport_record': dict, 'decision': str, 'reason': str}.
    """
    # TODO: Missing record/fuel => needs_review; excess <= 5 rejected;
    # excess > 5 approved. Do not add distance deviation rules.

    analysis = state["incident_analysis"]
    vehicle_number = analysis.vehicle_number
    claim_value = analysis.claim_value
    incident_date = analysis.incident_date
    record = lookup_transport_record.invoke({"vehicle_number": vehicle_number})

    dec = 'needs_review'


    if not record or not record['actual_fuel_litres'] or not record['approved_fuel_litres']:
        reason = 'blank everything'
    
    else:
        excess_litres = record['actual_fuel_litres'] - record['approved_fuel_litres']
        if excess_litres <= 5 :
            dec = 'rejected'
            reason = 'less than equal to 5'
        else:
            dec = 'approved'
            reason = 'greater than 5'

    return {'transport_record':record,'decision':dec,'reason':reason} 
    raise NotImplementedError("Complete fuel-variance rules")


def write_reply(state: ClaimState) -> dict:
    """Prewritten: Gemini call 2 after deterministic validation."""
    return {"coordinator_reply": generate_coordinator_reply(
        state["incident_text"], state["incident_analysis"],
        state["decision"], state["reason"],
    )}
