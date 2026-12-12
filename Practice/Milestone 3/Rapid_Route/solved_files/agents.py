"""Two Gemini-powered steps. Edit ONLY the quoted prompt placeholders."""
import os
from typing import Literal

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field


MODEL_NAME = "gemini-3.5-flash-lite"

# TASK A: Replace the text INSIDE the double-quoted placeholders.
# Keep the {incident_text} field unchanged.
ANALYSIS_PROMPT = """
You analyse incident reports for RapidRoute Logistics.
Classify the report into: "late_arrival, breakdown, fuel_variance".
Extract these fields: "vehicle_number, incident_type, claim_value, incident_date, issue_summary".
Interpret claim_value as: "delay minutes for late_arrival; repair amount in INR for breakdown; claimed excess fuel in litres for fuel_variance".
Incident date format: "use YYYY-MM-DD when reported, otherwise null (including for breakdown); never invent a date".
Do not invent vehicle registrations, amounts, or incident dates.
Report:\n{incident_text}
"""

# TASK B: Replace the text INSIDE the double-quoted placeholders.
# Keep all {named_fields} unchanged.
REPLY_PROMPT = """
Write a response for a RapidRoute transport coordinator.
Tone and length: "professional and concise, 2 to 4 short sentences with a clear next step".
Mandatory safeguards: "repeat the Python decision and reason faithfully; do not change the decision or invent facts".
Incident text: {incident_text}
Incident analysis: {incident_analysis}
Python decision: {decision}
Python reason: {reason}
Respond with a concise coordinator-ready message.
"""


class IncidentAnalysis(BaseModel):
    vehicle_number: str = Field(description="Vehicle registration from report")
    incident_type: Literal["late_arrival", "breakdown", "fuel_variance"]
    claim_value: float = Field(description="Delay minutes, repair INR, or excess fuel litres")
    incident_date: str | None = Field(default=None, description="YYYY-MM-DD or null")
    issue_summary: str = Field(description="Concise incident summary")


def _get_llm() -> ChatGoogleGenerativeAI:
    load_dotenv()
    if not os.getenv("GOOGLE_API_KEY"):
        raise RuntimeError("Missing GOOGLE_API_KEY. Run python setup.py first.")
    return ChatGoogleGenerativeAI(model=MODEL_NAME, temperature=0)


def analyze_incident(incident_text: str) -> IncidentAnalysis:
    """One Gemini call: classify and extract one Pydantic incident object."""
    llm = _get_llm()
    structured = llm.with_structured_output(IncidentAnalysis, method="json_schema")
    return structured.invoke(ANALYSIS_PROMPT.format(incident_text=incident_text))


def generate_coordinator_reply(
    incident_text: str,
    incident_analysis: IncidentAnalysis,
    decision: str,
    reason: str,
) -> str:
    """One Gemini call: write the reply; Python's decision is authoritative."""
    prompt = REPLY_PROMPT.format(
        incident_text=incident_text,
        incident_analysis=incident_analysis.model_dump_json(),
        decision=decision,
        reason=reason,
    )
    response = _get_llm().invoke(prompt)
    return str(response.content)
