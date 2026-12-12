"""CSV-backed LangChain tool. Complete the marked function body."""
from langchain_core.tools import tool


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
    raise NotImplementedError("Complete CSV lookup")
