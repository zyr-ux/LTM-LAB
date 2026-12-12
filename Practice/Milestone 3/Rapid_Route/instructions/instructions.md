# RapidRoute Logistics — Transport Incident Assessment
**AI Services | Agentic AI Practical Assessment | Duration: 135 minutes | 60 marks | Exactly 20 grading checks**

Technologies: Gemini 3.5 Flash-Lite, LangChain @tool, Pydantic, LangGraph conditional routing, Python, CSV, and StoreMySecret. The workflow makes two live Gemini calls per valid incident. Python—not Gemini—decides the outcome.

## 1. Business scenario

RapidRoute Logistics receives reports of delayed deliveries, vehicle breakdowns, and unexpectedly high fuel consumption. A coordinator currently examines the incident note, searches transport records, checks eligibility rules, and drafts a response manually.

Build a reusable command-line workflow that accepts an incident ID, reads its incident note, extracts structured facts with Gemini, looks up the matching transport record, applies deterministic Python rules, and drafts an appropriate reply. One incident is processed per execution. Do not hard-code incident IDs, decisions, model responses, or vehicle numbers.

The application supports exactly three incident types:

- `late_arrival`
- `breakdown`
- `fuel_variance`

**Goal:** Complete the marked functions in the six-module starter project. The shared state, token setup, Gemini model connector helper, and main execution program are prewritten. You must define the Pydantic incident schema, implement both Gemini-powered functions, fill the two extraction-prompt placeholders (the rest of both prompts is supplied), and implement the CSV lookup, three validation functions, and conditional LangGraph workflow.

## 2. Project layout

The starter project contains six application modules, plus a one-time `setup.py` utility. Use the existing files; do not introduce additional implementation modules.

```text
project_files/
  setup.py                 # Prewritten one-time StoreMySecret setup
  .env.example             # Example only; .env is generated locally
  state.py                 # Prewritten ClaimState TypedDict
  agents.py                # COMPLETE: Pydantic schema and two Gemini agent functions
  tools.py                 # COMPLETE: CSV lookup tool
  nodes.py                 # COMPLETE: three Python validations
  graph.py                 # COMPLETE: routing and graph wiring
  main.py                  # Prewritten final execution
  requirements.txt
  data/
    transport_records.csv
    incidents/
      TM-7101.txt ... TM-7108.txt
```

`setup.py` is not counted among the six application modules. The generated `.env` file is confidential and must not be submitted or shared. `main.py`, the CSV data, and the eight incident reports must not be changed.

## 3. One-time environment and Gemini setup (prewritten)

Run commands from inside project_files/.

```bash
python -m pip install -r requirements.txt
```

Open setup.py. Change the text within the double quotes for the following three values, using your own StoreMySecret account and the name of the approved saved token:

```python
STORE_USERNAME = "ENTER_YOUR_USERNAME"
STORE_PASSWORD = "ENTER_YOUR_PASSWORD"
STORE_DATA_NAME = "token"
```

Visit https://hitesh0404.pythonanywhere.com/, log into your account, and save the approved Gemini API token under the configured data name. Then run:

```bash
python setup.py
```

The supplied setup routine sends one authenticated HTTPS request to StoreMySecret and writes the returned key into local `.env` as `GOOGLE_API_KEY`. It prints success without displaying the token. A 401 means credentials are incorrect; a 404 means that data name was not found. Do not put the API token directly in `agents.py`, `main.py`, or a prompt. Never send your StoreMySecret password or generated `.env` file with a submission; remove credentials from `setup.py` before sharing your source code. If the API service is unavailable, report the failure rather than substituting a hard-coded token.

The Gemini model is already set to `gemini-3.5-flash-lite`. Do not change the model ID or add extra Gemini calls.

## 4. Input dataset contracts

The assessment pack includes `data/transport_records.csv` and eight text files in data/incidents/. Treat these as read-only.

| Field | Required type | Meaning |
| --- | --- | --- |
| trip_id | str | Trip reference |
| vehicle_number | str | Registration used for vehicle lookup |
| active | bool | Active flag; accept true/false values in CSV |
| insurance_valid_until | ISO date text | Insurance expiry for breakdown checks |
| scheduled_arrival | ISO datetime text | Used to identify the latest matching record and compute delay |
| actual_arrival | ISO datetime or blank | Actual arrival for delay validation |
| trip_status | str | e.g. completed or breakdown |
| planned_distance_km | float | Planned route distance |
| actual_distance_km | float | Recorded route distance |
| approved_fuel_litres | float | Approved fuel allocation |
| actual_fuel_litres | float | Actual fuel consumed |

If multiple records match a vehicle, choose the one with the latest valid `scheduled_arrival` datetime, not the last CSV row or greatest text trip_id. Convert distance/fuel fields to Python floats (or `None` when missing/invalid), `active` to a Boolean, and treat blank date fields as `None`; see Section 6 for scheduled-date sorting and Section 7 for invalid-date validation. Do not change the dataset.

Sample incident file (data/incidents/TM-7101.txt):

```text
Transport incident TM-7101. On 2026-12-08 the driver of vehicle MH12AB1234
reported arriving 60 minutes late because of heavy traffic. Please review
this late-arrival claim against the latest transport record.
```

A valid ID such as TM-7101 should read the corresponding incident file; an unknown ID must produce a not-found response without making a Gemini call.

## 5. Implement the Pydantic schema and Gemini agents — `agents.py`

The file supplies imports, two prompt templates, a fixed Gemini model name, and `_get_llm()` (which loads `GOOGLE_API_KEY` from `.env`). Only the three assessed definitions below have incomplete bodies:
1. `IncidentAnalysis`(BaseModel) — create a validated data object for the first Gemini result.
2. analyze_incident(incident_text: str) -> `IncidentAnalysis` — classify and extract with one Gemini call.
3. generate_coordinator_reply(incident_text: str, incident_analysis: `IncidentAnalysis`, decision: str, reason: str) -> str — draft the coordinator reply with one Gemini call.

Do not change the function names, signatures, `_get_llm()`, the model ID, or the fields in braces such as `{incident_text}`. A valid incident must use exactly two Gemini calls in total. No Gemini call is allowed inside CSV lookup, Python validators, or graph routing.

### 5.1 Task A — Define `IncidentAnalysis`

Complete:

```python
class IncidentAnalysis(BaseModel):
    ...
```

| Field | Python type | Required meaning |
| --- | --- | --- |
| `vehicle_number` | `str` (required) | Registration from the report; never fabricate one |
| `incident_type` | `Literal["late_arrival", "breakdown", "fuel_variance"]` | Exactly one of the three listed incident types |
| `claim_value` | `float` (required) | Reported delay minutes, breakdown repair INR, or claimed fuel excess litres |
| `incident_date` | `str \| None = None` | YYYY-MM-DD if reported; None if absent, including breakdown incidents |
| `issue_summary` | `str` (required) | Short factual description of the incident |

Use Pydantic Field descriptions to make the intended extraction unambiguous. The first Gemini call must produce an `IncidentAnalysis` object, not plain text or a dictionary. Invalid `incident_type` values must fail Pydantic validation. For a `breakdown` with an absent incident date, return `incident_date`=`None`; the Python `breakdown` validator will then decide `needs_review`.

Illustrative return value:

```python
IncidentAnalysis(
    vehicle_number='MH12AB1234',
    incident_type='late_arrival',
    claim_value=60.0,
    incident_date='2026-12-08',
    issue_summary='Driver reported a 60-minute delay due to traffic'
)
```

### 5.2 Task B — Complete the extraction prompt and `analyze_incident()`

- "FILL_IN_THE_THREE_SUPPORTED_INCIDENT_TYPES" → enter the three exact types from Section 1.
- "FILL_IN_ALL_FIVE_REQUIRED_FIELDS" → enter the five exact Pydantic field names from Section 5.1.

The claim units and date/missing-date policy are already given and must not become extra writing tasks. Do not alter `{incident_text}`.

Signature: `analyze_incident(incident_text: str) -> IncidentAnalysis`

Input: raw contents of one TM-....txt incident report. Return: validated `IncidentAnalysis` object.

In the function body, call `_get_llm()` , configure structured output with the `IncidentAnalysis` schema (for example `.with_structured_output(IncidentAnalysis, method="json_schema")` ), substitute the incident text in the prompt, and invoke Gemini once. Do not look up the CSV, calculate the decision, or write the reply here.

### 5.3 Task C — Implement the reply function

Signature:

```python
def generate_coordinator_reply(
    incident_text: str,
    incident_analysis: IncidentAnalysis,
    decision: str,
    reason: str,
) -> str:
    ...
```

Inputs: original report, the validated Pydantic object, Python decision, and Python reason. Return: one plain Python str containing the generated response, not a LangChain AI-message object.

Format the prompt with the four existing {...} fields, use `_get_llm()` once, and return response content as text. Represent incident_analysis as structured JSON text if helpful (Pydantic offers .model_dump_json()). The reply may vary in wording but must not override the deterministic decision or introduce unsupported facts.

Example: With `decision="needs_review"` and reason="Insurance expired before incident date", the response should request coordinator review and mention the actual reason—not independently approve the breakdown.

## 6. LangChain CSV lookup and input typing — `tools.py`

Complete the existing decorated function:

```python
@tool
def lookup_transport_record(vehicle_number: str) -> dict:
    ...
```

Input: vehicle registration such as "MH12AB1234". Return: dictionary containing the latest valid matching transport record, or {} if no matching record exists. The function is already wrapped by @tool, so a validation node calls it using:

```python
record = lookup_transport_record.invoke({"vehicle_number": vehicle_number})
```

Required steps (all are part of this function):

1. Load `data/transport_records.csv` and match `vehicle_number` after trimming spaces and normalizing letter case. Only matching vehicles are considered.
2. Parse `scheduled_arrival` values as datetimes for comparison (for example, pd.to_datetime(..., errors="coerce")). Ignore rows with an unparseable scheduled date when selecting the latest trip. Choose the matching record having the most recent valid scheduled datetime. Do not rely on CSV row order or lexical `trip_id` sorting. If none are valid, return {}.
3. Coerce all four numerical fields—`planned_distance_km`, `actual_distance_km` , `approved_fuel_litres`, `actual_fuel_litres`—to Python float; if blank or not numeric, return `None` for that field. The later validators must check `None` before calculations.
4. Convert `active` to a Python bool (true, 1, yes → `True`; false, 0, no → `False`). Preserve the remaining identity/status fields as strings.
5. Keep `scheduled_arrival`, `actual_arrival` , and `insurance_valid_until` available under those exact keys. In the returned dictionary, these remain ISO date/datetime strings (or `None` when blank); the validators parse them when applying business rules. The lookup must not replace a malformed `actual_arrival` or insurance date with a guessed date.

Typed example (illustrative):

```python
{
         "trip_id": "TR-0002",
         "vehicle_number": "MH12AB1234",
         "active": True,
         "scheduled_arrival": "2026-12-08T08:00:00",
         "actual_arrival": "2026-12-08T09:00:00",
         "insurance_valid_until": "2027-05-01",
         "trip_status": "completed",
         "planned_distance_km": 190.0,
         "actual_distance_km": 195.0,
         "approved_fuel_litres": 40.0,
         "actual_fuel_litres": 43.0,
}
```

This example identifies TR-0002 as the latest record for MH12AB1234 in the included CSV. The `active` field is converted but is not an extra eligibility rule; no rule asks candidates to reject inactive vehicles. Do not call Gemini from this function.

## 7. LangGraph state and deterministic validation — `state.py` / `nodes.py`

### 7.1

`state.py` already contains `ClaimState`, a TypedDict shared across LangGraph nodes. It describes the values passed between steps; it is not a CSV DataFrame or a user-entered variable. At the beginning, `main.py` supplies incident_id and incident_text. The prewritten node `triage_and_extract()` makes Gemini call 1, then updates the state with:

```python
analysis = analyze_incident(state["incident_text"])
return {"incident_analysis": analysis}
```

analysis is the Pydantic `IncidentAnalysis` object from Section 5, so the subsequent validation node accesses it using dot notation:

```python
analysis = state["incident_analysis"]
vehicle_number = analysis.vehicle_number
claim_value = analysis.claim_value
incident_date = analysis.incident_date
record = lookup_transport_record.invoke({"vehicle_number": vehicle_number})
```

`vehicle_number`, `claim_value`, and `incident_date` come from the Gemini call where it extracts them from the incident text, validated by Pydantic, and placed in the state by the prewritten node. `triage_and_extract()` and `write_reply()` are prewritten. Every validation function returns only the state updates:

```python
{
         "transport_record": record, # dict from LangChain tool; may be {}
         "decision": "approved",      # or needs_review / rejected
         "reason": "Clear deterministic reason based on the rule",
}
```

Complete only these three function bodies:

```python
def check_late_arrival(state: ClaimState) -> dict: ...
def check_breakdown(state: ClaimState) -> dict: ...
def check_fuel_variance(state: ClaimState) -> dict: ...
```

Allowed decision strings: `approved`, `needs_review`, rejected. Gemini must not set these decisions. Follow the order of the rules below; missing/invalid information requiring review has priority when specified.

### 7.2 `check_late_arrival()` — timestamps and delay

1. Fetch the record by analysis.vehicle_number. Missing record or missing `scheduled_arrival` / `actual_arrival` → needs_review.
2. Parse both timestamp strings with datetime.fromisoformat(...) or an equivalent strict ISO parser, inside a try block. If either timestamp is malformed or unparseable, return `needs_review` with a reason such as "Invalid arrival timestamp"; do not allow a ValueError to stop the application.
3. Calculate `delay_minutes` = (actual - scheduled).total_seconds() / 60.
4. Compare the reported delay (analysis.claim_value) with the calculated delay. If `abs(reported - delay_minutes) > 15` → `needs_review` (the 15-minute limit itself is acceptable).
5. Otherwise calculated delay `<= 30` → `rejected`; calculated delay `> 30` → approved. A delay of exactly 30 minutes is rejected.

Examples: scheduled 08:00, actual 09:00, reported 60 → approved. Actual 08:55 but reported 90 → `needs_review` (35-minute mismatch). Actual 08:30 and reported 30 → rejected. Actual "invalid" → needs_review.

### 7.3 `check_breakdown()` — status, date validation, repair amount

1. Fetch the record by vehicle. Missing record → needs_review.
2. If the record's normalized `trip_status` is not `breakdown` → rejected.
3. Obtain `incident_date` from the Pydantic object and `insurance_valid_until` from the lookup dictionary. If either is absent/blank → needs_review.
4. Validate and parse both dates using date.fromisoformat(str(value)) (or equivalent) inside a try/except ValueError block. Both must be valid ISO dates (YYYY-MM-DD). Malformed strings, impossible dates (e.g. 2026-02-30), or failed parsing → `needs_review` with a reason such as "Invalid insurance or incident date".
5. If `valid_until < incident_day` → `needs_review` because insurance had expired. Insurance expiring on the incident date remains valid.
6. Otherwise `analysis.claim_value > 25000` → `needs_review` ; `<= 25000` → `approved` .

Examples: valid insurance through 2026-12-08 for an incident on 2026-12-08 and repair ₹25,000 → approved. Insurance through 2026-12-07 for incident 2026-12-08 → `needs_review` . Insurance "bad-date" → needs_review. Trip status completed → `rejected` before insurance checks.

### 7.4 `check_fuel_variance()` — typed numerical difference

1. Fetch the record. Missing record, `actual_fuel_litres` is `None`, or `approved_fuel_litres` is `None` → needs_review.
2. The lookup already converted these fields to numeric values. Compute `excess_litres` = `actual_fuel_litres` - approved_fuel_litres.
3. Excess `<= 5` litres → `rejected`; excess `> 5` litres → approved. Exactly five litres is rejected.

Examples: actual 50.0, `approved` 40.0 → excess 10.0, approved. Actual 45.0, `approved` 40.0 → excess 5.0, rejected. Blank actual fuel → `needs_review` .

Do not add the historical route-deviation (>10%), fuel claim-mismatch (>3 litres), or `active`-flag eligibility rules. They are outside this simplified assessment.

## 8. LangGraph conditional routing — `graph.py`

### 8.1 route_by_type(state: `ClaimState`) -> str

The function reads state["incident_analysis"].incident_type. The allowed values come from the IncidentAnalysis.incident_type Pydantic field in Section 5.1, which Gemini fills in its first call. Therefore the mapping is not a new undefined variable; it maps three valid string values to the corresponding registered LangGraph node names:

| Gemini-extracted incident_type | Routing function returns |
| --- | --- |
| "late_arrival" | "check_late_arrival" |
| "breakdown" | "check_breakdown" |
| "fuel_variance" | "check_fuel_variance" |

`route_by_type()` returns only the selected node name, not the decision or a ClaimState. Pydantic already restricts incident types to those three strings.

### 8.2 `build_workflow()` — nodes and graph edges

Return a compiled StateGraph(`ClaimState`) . Five actual graph nodes are needed: triage_and_extract, check_late_arrival , check_breakdown, check_fuel_variance , write_reply. route_by_type is the conditional routing callback, not another graph node and not a Gemini call.

Wire the graph in this order:

```text
START
  |
  v
triage_and_extract          (Gemini call 1; populates incident_analysis)
  |
  +-- route_by_type (conditional edges: choose ONE validator)
       |-- late_arrival --> check_late_arrival --+
       |-- breakdown ----> check_breakdown -----+--> write_reply --> END
       +-- fuel_variance -> check_fuel_variance -+
```

A conditional edge only determines which validation node runs next. It does not automatically tell LangGraph where that node should go afterward. Each of the three possible validators must have one normal outgoing edge to the common write_reply node; otherwise one or more branches will not reliably reach Gemini call 2. Configure the equivalents.

Also connect START → triage_and_extract and write_reply → END . Use add_conditional_edges("triage_and_extract", route_by_type, ...) for the three possible destinations. Compile and return the compiled graph. Exactly one validator runs for each incident; all three alternatives ultimately converge at write_reply.

## 9. Prewritten final execution — `main.py`

`main.py` is already complete. Do not edit it. It accepts an incident ID, validates it and checks that its .txt file exists before constructing or invoking the graph. That is why an unknown ID must produce zero Gemini calls. For a valid ID it reads the text, invokes the compiled graph once, then prints the Pydantic extraction and state outputs.

```bash
python main.py TM-7101
# Or run interactively:
python main.py
```

Illustrative output:

```text
Incident ID: TM-7101
Vehicle: MH12AB1234
Type: late_arrival
Reported claim: 60.0
Incident date: 2026-12-08
Issue: Driver reported a traffic delay
Decision: approved
Reason: Delay 60 minutes exceeds 30-minute tolerance
Coordinator reply: [Gemini response reflecting the approved decision and reason]
```

Unknown ID:

```text
Incident not found: TM-9999
```

There must be exactly two live Gemini calls for a successfully processed valid incident—one analysis and one reply—and zero for an invalid incident ID. The 20 independent offline grading checks verify deterministic behavior and simulated graph wiring without requiring Gemini credentials.

## 10. Assessment evaluation — 20 checks / 60 marks

Every check is worth 3 marks. The examiner evaluates function behavior, input/output contracts, and the overall integration. Exact Gemini-generated prose is not graded.

| Check | Validation focus | Marks |
| --- | --- | --- |
| T01 | Correct Pydantic incident schema and allowed types | 3 |
| T02 | Complete, valid Gemini prompt instructions and preserved prompt placeholders | 3 |
| T03 | One-time StoreMySecret setup writes .env without exposing the token | 3 |
| T04 | Select the latest matching record by scheduled-arrival datetime | 3 |
| T05 | Return {} when no matching vehicle record exists | 3 |
| T06 | Convert numeric/Boolean fields and preserve optional date fields correctly | 3 |
| T07 | Review missing and malformed late-arrival timestamps | 3 |
| T08 | Review reported-versus-actual delay mismatches over 15 minutes | 3 |
| T09 | Apply 30-minute late-arrival boundary accurately | 3 |
| T10 | Handle missing records and incorrect breakdown trip status | 3 |
| T11 | Review expired, missing, or invalid incident/insurance dates | 3 |
| T12 | Apply ₹25,000 repair threshold correctly | 3 |
| T13 | Review missing fuel data | 3 |
| T14 | Apply 5-litre fuel threshold accurately | 3 |
| T15 | Return correct validation node for all three incident types | 3 |
| T16 | Construct five nodes, three branch-to-reply edges and conditional routing | 3 |
| T17 | Execute exactly one selected validation branch | 3 |
| T18 | Reject an invalid incident ID before any Gemini call | 3 |
| T19 | Make exactly two Gemini invocations for a valid incident | 3 |
| T20 | Complete incident-to-reply workflow with correct deterministic decision | 3 |

Total: 20 checks × 3 marks = 60 marks.

## 11. Constraints and completion checklist

- Do not alter the supplied CSV, incident text files, `main.py`, or the shared state contract. Complete the three TODOs in `agents.py` and the two extraction-prompt placeholders; leave `_get_llm()` and the StoreMySecret setup flow intact.
- Use one LangChain @tool, one LangGraph graph, three deterministic validation branches, and exactly two live Gemini calls.
- Keep `GOOGLE_API_KEY` out of source code; use python `setup.py` to retrieve it from StoreMySecret. Do not include `.env`, credentials, or raw token in submissions.
- Do not implement business decisions inside prompts, Gemini functions, graph routing, or main.py.
- All three incident types must work with the same code. Use supplied IDs as examples, not special-case logic.
- Confirm the independent Python validation rules work before consuming live Gemini requests.
- Once complete, verify a valid incident end-to-end, verify a second incident type, and verify an invalid ID is `rejected` with no Gemini calls.

## 12. Suggested time allocation

| Activity | Minutes |
| --- | --- |
| Configure token setup, Pydantic schema and prompts | 20 |
| Implement both Gemini agent functions | 20 |
| Implement CSV lookup | 15 |
| Implement three validation functions | 45 |
| Implement LangGraph routing and graph compilation | 25 |
| Run, debug, and verify execution | 10 |
| Total | 135 |

Instructor scope note: The application demonstrates controlled LLM-powered steps, structured extraction, tool use, state transitions and conditional routing. It does not require autonomous agent planning, retries, RAG, a database, or cloud deployment.
