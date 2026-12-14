from typing import TypedDict
from agents import RequestAnalysis

class RequestState(TypedDict, total=False):
    request_id: str
    request_text: str
    request_analysis: RequestAnalysis
    record: dict
    decision: str
    reason: str
    reply: str
