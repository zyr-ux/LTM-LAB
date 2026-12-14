"""Prewritten CLI. Run python main.py WC-1001."""
import re
import sys
from pathlib import Path
from graph import build_workflow

DATA_DIR = Path(__file__).resolve().parent / "data" / "requests"

def process_request(request_id: str) -> dict:
    request_id = request_id.strip().upper()
    if not re.fullmatch(r"WC-\d{4}", request_id):
        print(f"Request not found: {request_id}")
        return {}
    path = DATA_DIR / f"{request_id}.txt"
    if not path.is_file():
        print(f"Request not found: {request_id}")
        return {}
    result = build_workflow().invoke({"request_id": request_id, "request_text": path.read_text(encoding="utf-8")})
    print("Request ID:", request_id)
    print("Analysis:", result["request_analysis"].model_dump_json())
    print("Decision:", result["decision"])
    print("Reason:", result["reason"])
    print("Reply:", result["reply"])
    return result

if __name__ == "__main__":
    process_request(sys.argv[1] if len(sys.argv) > 1 else input("Enter request ID: "))
