# ========================================================================
# QUESTION 1 OF 1 — WarrantyCare — Consumer Product Warranty Requests
# This question is answered across 4 file(s): project_files/agents.py, project_files/tools.py, project_files/nodes.py, project_files/graph.py
# You are editing project_files/nodes.py. Save every file you change (Ctrl/Cmd + S) before Run Test.
# Code left in another question's files is NOT counted for this question.
# ========================================================================

"""Gemini nodes, common eligibility gate, and deterministic validators."""
import math
from datetime import date
from agents import analyze_request, generate_reply
from state import RequestState
from tools import lookup_record
import numpy as np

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

    analysis = state['request_analysis']
    record = lookup_record.invoke({'warranty_id':analysis.warranty_id})

    if not record:
        dec = 'needs_review'
        
    elif not record['active']:
        dec = 'rejected'
        
    else:
        try:
            event_date = parse_day(analysis.event_date)
            valid_from = parse_day(record['valid_from'])
            valid_until = parse_day(record['valid_until'])
            amount = analysis.claim_amount

            if not event_date or not valid_from or not valid_until or valid_from>valid_until:
                dec = 'needs_review'
            
            elif event_date < valid_from or event_date > valid_until:
                dec = 'rejected'

            elif not amount or amount <=0 or not math.isfinite(amount):
                dec = 'needs_review'
        
            else:
                dec = 'eligible'
        except:
            dec = 'needs_review'

    return {'record':record,'decision':dec,'reason':'idk'}

def check_repair(state: RequestState) -> dict:
    """TODO: Apply repair rules to the already eligible record."""
    analysis = state['request_analysis']
    record = state['record']

    if record['recorded_cost'] is None or record['deductible'] is None or record['deductible'] < 0 or record['recorded_cost'] <0:
        dec = 'needs_review'
    
    elif abs(analysis.claim_amount - record['recorded_cost']) > 100:
        dec = 'needs_review'
    
    elif analysis.claim_amount <= record['deductible']:
        dec = 'rejected'
    
    elif analysis.claim_amount - record['deductible'] > 5000:
        dec = 'needs_review'
    
    else:
        dec = 'approved'
    
    return {'decision':dec,'reason':'idk'}

    ...


def check_replacement(state: RequestState) -> dict:
    """TODO: Apply replacement rules to the already eligible record."""
    analysis = state['request_analysis']
    record = state['record']

    if record['stock_units'] is None or record['stock_units'] < 0 or not record['stock_units'].is_integer() or record['replacement_limit'] is None or record['replacement_limit'] < 0:
        dec = 'needs_review'
    
    elif analysis.claim_amount > record['replacement_limit']:
        dec = 'rejected'
    
    elif record['stock_units'] < 1:
        dec = 'needs_review'
    
    else:
        dec = 'approved'
    
    return {'decision':dec,'reason':'idk'}
    ...


def check_service_fee(state: RequestState) -> dict:
    """TODO: Apply service_fee rules to the already eligible record."""
    analysis = state['request_analysis']
    record = state['record']

    if record['visit_count'] is None or record['visit_count'] < 0 or not record['visit_count'].is_integer() or record['fee_per_visit'] is None or record['fee_per_visit'] < 0:
        dec = 'needs_review'
    
    elif record['service_status'].strip().lower() != 'completed':
        dec = 'rejected'
    
    elif abs(analysis.claim_amount - (record['visit_count']*record['fee_per_visit'])) > 1:
        dec = 'needs_review'
    
    
    elif analysis.claim_amount > 2000:
        dec = 'needs_review'
    
    else:
        dec = 'approved'
    
    return {'decision':dec,'reason':'idk'}
       

    ...
def write_reply(state: RequestState) -> dict:
    """Draft one final reply using the Python result."""
    return {"reply": generate_reply(state["request_text"], state["request_analysis"], state["decision"], state["reason"])}
