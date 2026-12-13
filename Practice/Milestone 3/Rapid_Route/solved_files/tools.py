"""Transport records lookup with a LangChain tool wrapper."""
from pathlib import Path
import pandas as pd
from langchain_core.tools import tool

DATA_PATH = Path(__file__).resolve().parent / "data" / "transport_records.csv"
NUMERIC_FIELDS = (
    "planned_distance_km", "actual_distance_km",
    "approved_fuel_litres", "actual_fuel_litres",
)


@tool
def lookup_transport_record(vehicle_number: str) -> dict:
    """Return newest CSV record for vehicle_number by scheduled_arrival, or {}."""

    df = pd.read_csv(DATA_PATH, dtype=str, keep_default_na=False)

    df["vehicle_number"] = df["vehicle_number"].astype(str).str.strip().str.upper()
    matching = df[df["vehicle_number"] == vehicle_number.strip().upper()]
    
    if matching.empty:
        return {}
    
    matching["date"] = pd.to_datetime(matching["scheduled_arrival"], errors="coerce")
    matching = matching.dropna(subset=["date"])
    
    if matching.empty:
        return {}
    
    matching = matching.sort_values("date", kind="stable")
    
    row = matching.iloc[-1].drop(labels="date").to_dict()
    
    for field in NUMERIC_FIELDS:
        value = pd.to_numeric(row.get(field), errors="coerce")
        if pd.notna(value):
            row[field] = float(value)
        else:
            row[field] = None
    
    row["active"] = str(row["active"]).strip().lower() in {"true", "1", "yes"}
    # Keep missing strings as None for downstream validators.
    for col in ("scheduled_arrival", "actual_arrival", "insurance_valid_until"):
        row[col] = row.get(col) or None
    
    return row
