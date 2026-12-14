"""Typed lookup; one CSV record per workflow."""
import csv
import math
from datetime import date
from pathlib import Path
from langchain_core.tools import tool

DATA_PATH = Path(__file__).resolve().parent / "data" / "warranty_records.csv"


@tool
def lookup_record(warranty_id: str) -> dict:
    """TODO: Return the latest matching record by valid revision_date or an empty dict."""
    ...
