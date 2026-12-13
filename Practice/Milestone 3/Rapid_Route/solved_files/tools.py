"""CSV-backed LangChain tool. Complete the marked function body."""
from langchain_core.tools import tool
from pathlib import Path
import pandas as pd

DATA_PATH = Path(__file__).resolve().parent / "data" /"transport_records.csv"
NUMERIC_FIELDS = (
    "planned_distance_km", "actual_distance_km",
    "approved_fuel_litres", "actual_fuel_litres",
)


@tool
def lookup_transport_record(vehicle_number: str) -> dict:

    df=pd.read_csv(DATA_PATH, dtype=str)

    df["vehicle_number"]=df["vehicle_number"].str.strip().str.upper()
    matching=df[df["vehicle_number"]==vehicle_number.strip().upper()]

    matching["date"] = pd.to_datetime(matching["scheduled_arrival"], errors="coerce")
    matching = matching.dropna(subset=["date"])
    if matching.empty:
        return {}

    matching = matching.sort_values("date").iloc[-1].copy()
    matching = matching.drop("date")

    for field in NUMERIC_FIELDS:
        matching[field]  = pd.to_numeric(matching[field], errors="coerce").astype("float")

    matching["active"] = matching["active"].strip().lower() in {"true", "1", "yes"}

    return matching.to_dict()