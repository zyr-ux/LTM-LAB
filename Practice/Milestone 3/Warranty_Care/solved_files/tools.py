# ========================================================================
# QUESTION 1 OF 1 — WarrantyCare — Consumer Product Warranty Requests
# This question is answered across 4 file(s): project_files/agents.py, project_files/tools.py, project_files/nodes.py, project_files/graph.py
# You are editing project_files/tools.py. Save every file you change (Ctrl/Cmd + S) before Run Test.
# Code left in another question's files is NOT counted for this question.
# ========================================================================

"""Typed lookup; one CSV record per workflow."""
import csv
import math
from datetime import date
from pathlib import Path
from langchain_core.tools import tool
import pandas as pd
import numpy as np

DATA_PATH = Path(__file__).resolve().parent / "data" / "warranty_records.csv"
NUMERIC_FIELDS = ('recorded_cost', 'deductible', 'stock_units', 'replacement_limit', 'visit_count', 'fee_per_visit')

@tool
def lookup_record(warranty_id: str) -> dict:
    """TODO: Return the latest matching record by valid revision_date or an empty dict."""

    df = pd.read_csv(DATA_PATH,dtype=str)
    df['warranty_id'] = df['warranty_id'].str.strip().str.upper()
    matching = df[df['warranty_id']==warranty_id.strip().upper()]

    matching['date'] = pd.to_datetime(matching['revision_date'],errors='coerce')
    matching = matching.dropna(subset=['date'])

    if matching.empty:
        return {}

    matching = matching.sort_values('date',ascending=False).iloc[0]

    for col in NUMERIC_FIELDS:
        value = pd.to_numeric(matching[col],errors='coerce')
        if pd.isna(value):
            matching[col] = None
        else:
            matching[col] = float(value)
        

    matching['active'] = matching['active'].strip().lower() in {'yes','true','1'}

    for col in ('valid_from','valid_until'):
        if pd.isna(matching[col]):
            matching[col] = None
        else:
            if matching[col].strip() == '':
                matching[col] = None

    return matching.to_dict()
