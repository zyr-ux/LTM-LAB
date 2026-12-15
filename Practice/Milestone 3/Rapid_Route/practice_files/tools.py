"""CSV-backed LangChain tool. Complete the marked function body."""
from langchain_core.tools import tool
import pandas as pd
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parent / 'data' / 'transport_records.csv'

@tool
def lookup_transport_record(vehicle_number: str) -> dict:
    """Find the vehicle's latest trip by scheduled_arrival; return {} if missing.

    Dataset: data/transport_records.csv. Coerce numeric fuel/distance fields to
    float (invalid/blank -> None); active to bool. Compare parsed scheduled
    arrival datetimes to find the newest valid match. Retain date strings
    for validators; convert blank dates to None. Return the row as a dict.
    """
    # TODO: Read CSV, match vehicle registration, sort by scheduled_arrival,
    # convert numeric/bool values, preserve optional date strings/None,
    # and return the newest row (or {}). See instructions Section 6.

    df = pd.read_csv(DATA_PATH,dtype=str)
    df['vehicle_number'] = df['vehicle_number'].str.strip().str.upper()
    matching = df[df['vehicle_number']==vehicle_number.strip().upper()]

    matching['date'] = pd.to_datetime(matching['scheduled_arrival'],errors='coerce')
    if matching.empty:
        return {}

    matching = matching.sort_values('date').iloc[-1]

    for col in ('planned_distance_km', 'actual_distance_km','approved_fuel_litres', 'actual_fuel_litres'):
        matching[col] = pd.to_numeric(matching[col],errors='coerce').astype(float)

    matching['active'] = matching['active'].strip().lower() in {'true','1','yes'}

    return matching.to_dict()

    
    raise NotImplementedError("Complete CSV lookup")
