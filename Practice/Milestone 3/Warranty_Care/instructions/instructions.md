# WarrantyCare — Consumer Product Warranty Requests

**AI Services | Agentic AI | Practice | 20 checks | 60 marks**

> **Your exam workspace (read first)**
>
> This exam runs entirely in VS Code (`code-server`). Your workspace already contains the project under `project_files/` with the dataset and all prewritten modules in place. You edit only the files listed in §2 below and complete the marked TODOs and the two extraction-prompt placeholders.
>
> **Files you will see:**
>
> ```text
> project_files/
>   agents.py tools.py nodes.py graph.py   ← you edit these
>   state.py main.py setup.py              ← prewritten, do not change
>   requirements.txt .env.example .gitignore
>   data/warranty_records.csv
>   data/requests/WC-1001.txt … WC-1008.txt
> ```
>
> Dependencies are already installed in the environment (`requests`, `python-dotenv`, `pydantic`, `pandas`, `langchain-core`, `langchain-google-genai`, `langgraph`, `pytest`). You do not need to run `pip install`.
>
> Installed VS Code extensions: `basedpyright` (Python language server / IntelliSense), Python Debugger (`debugpy`), Rainbow CSV, Markdown All in One, DotENV.
>
> **How to run your code (from the `project_files` directory):**
>
> ```bash
> python main.py WC-1001   # a valid request
> python main.py WC-9999   # an unknown ID
> ```
>
> Running live against Gemini is optional and requires the one-time key setup in §3. Your submission is graded by an offline automated suite that does not consume Gemini credits, so you can complete and submit this exam without a Gemini key — the key only lets you watch the full agent run live.
>
> Submit by saving the six completed modules in place (see §13). Do not submit `.env`, credentials, or cache files.

---

## 1. Business scenario

WarrantyCare receives unstructured customer reports about consumer product warranty requests. A coordinator currently extracts the facts, looks up the latest record, checks eligibility and category rules, and drafts a response manually.

Build a command-line workflow to automate this process for one request per execution. The data and rules are fictional and solely for assessment.

- **Supported request types:** `repair`, `replacement`, `service_fee`
- **Currency:** All monetary amounts are INR.
- **Responsibilities:** Gemini extracts facts and writes the final response. Deterministic Python, not Gemini, decides the outcome.

## 2. Project layout and scope

```text
project_files/
  agents.py              # schema, two prompts, two model calls
  tools.py               # LangChain @tool CSV lookup
  nodes.py               # shared eligibility and three validators
  graph.py               # routing and graph construction
  state.py               # prewritten TypedDict
  main.py                # prewritten CLI
  setup.py               # prewritten credential setup
  requirements.txt
  .env.example
  .gitignore
  data/
    warranty_records.csv
    requests/
      WC-1001.txt ... WC-1008.txt
```

Complete only the marked TODOs and the two extraction-prompt placeholders. Preserve file names, function signatures, state keys, dataset, `main.py` and the setup helper. Do not add implementation modules, hard-code IDs or decisions, or add extra model calls, RAG or retries. Python standard library is allowed.

## 3. One-time environment and Gemini setup

From `project_files`, open `setup.py` and replace `STORE_USERNAME`, `STORE_PASSWORD` and `STORE_DATA_NAME` (default `token`) with your approved StoreMySecret account values. Save the approved Gemini API key at https://hitesh0404.pythonanywhere.com/ and run:

```bash
python setup.py
```

The helper writes `GOOGLE_API_KEY` into local `.env` without printing the token. HTTP `401` means incorrect credentials; `404` means the named data was not found.

Do not submit `.env` or credential-filled `setup.py`. Keep the supplied `gemini-3.5-flash-lite` model ID. Report service or model failures rather than fabricating a result.

---

# Input and lookup contracts

## 4. Dataset and input

Each `WC-NNNN` ID maps to `data/requests/WC-NNNN.txt`. The prewritten CLI trims and uppercases the ID. An unknown or malformed ID prints a not-found response and returns an empty dictionary before constructing a graph or contacting Gemini.

Sample request (`data/requests/WC-1001.txt`):

```text
WarrantyCare request WC-1001. Event date: 2026-12-08. warranty_id: AC-101. The customer requests review of a repair invoice for INR 4500. Please assess this repair request.
```

| CSV field | Type and meaning |
| --- | --- |
| `record_id` | `str`: revision row identifier |
| `warranty_id` | `str`: lookup ID; trim and uppercase |
| `revision_date` | `str`: strict `YYYY-MM-DD`; latest date wins |
| `active` | `bool`: `true` / `1` / `yes` after trim and lowercase |
| `valid_from`, `valid_until` | `str` or `None`: inclusive validity dates |
| `recorded_cost` | `float` or `None`: recorded cost |
| `deductible` | `float` or `None`: deductible |
| `stock_units` | `float` or `None`: stock units |
| `replacement_limit` | `float` or `None`: replacement limit |
| `visit_count` | `float` or `None`: visit count |
| `fee_per_visit` | `float` or `None`: fee per visit |
| `service_status` | `str`: trim and lowercase |

## 5. Implement `lookup_record` — `tools.py`

Signature: `lookup_record(warranty_id: str) -> dict`. Keep the supplied `@tool` decorator.

1. Read the CSV at `DATA_PATH`.
2. Match the ID case-insensitively after trimming both sides.
3. Ignore matching rows with invalid `revision_date` (require strict `YYYY-MM-DD`).
4. Choose latest valid date; on ties choose first CSV row. Return `{}` when there is no valid match.
5. Do not filter inactive records before selecting the newest revision.
6. Return all selected CSV fields.
7. Convert the six numeric fields to floats; blank, nonnumeric, `NaN` or infinity become `None`.
8. Convert `active` using the table rule (`True` if `active` field is `true` or `1` or `yes`); all other strings become `False`.
9. Trim validity dates (both `valid_from` and `valid_until`); blank becomes `None`, other strings remain for gate validation.
10. Normalize the lookup ID and status field as specified. Leave remaining fields as strings.

---

# Gemini and common eligibility

## 6. Implement `agents.py`

Keep `getllm()`, `MODEL_NAME` and `REPLY_PROMPT` unchanged. Fill in the extraction-prompt placeholders: three supported request types and all five field names. Preserve `{request_text}`. The returned extraction must be a Pydantic model, not a dictionary.

| `RequestAnalysis` field | Required contract |
| --- | --- |
| `warranty_id` | `str` (required) |
| `request_type` | `Literal["repair", "replacement", "service_fee"]` |
| `claim_amount` | `float \| None = None`; reported INR amount |
| `event_date` | `str \| None = None`; `YYYY-MM-DD` if reported |
| `issue_summary` | `str` (required) |

- **`analyze_request(request_text: str) -> RequestAnalysis`:** Call `getllm().with_structured_output(RequestAnalysis, method="json_schema")`. Invoke once with the formatted `ANALYSIS_PROMPT`. Return the resulting model. Do not invent missing dates or amounts.
- **`generate_reply(request_text: str, request_analysis: RequestAnalysis, decision: str, reason: str) -> str`:** Format `REPLY_PROMPT` with all four fields. Serialize analysis with `model_dump_json()`. Invoke `getllm()` once and return `str(response.content)`. The response must communicate the Python decision and reason faithfully.

Supplied `triage_and_extract` and `write_reply` call these functions.

## 7. Implement `check_eligibility` — `nodes.py`

Input: `state: RequestState` with `request_analysis`. Call `lookup_record.invoke({'warranty_id': analysis.warranty_id})` exactly once. Return a dictionary containing `record`, `decision` and `reason` on all paths.

Apply the following rules in order; stop at the first match:

1. No record: `needs_review`.
2. Inactive record: `rejected`.
3. Missing or invalid `event_date`, `valid_from`, `valid_until`, or `start > end`: `needs_review`. Use supplied `parse_day()`.
4. Event outside inclusive validity period: `rejected`.
5. Amount missing, nonfinite or `<= 0`: `needs_review`.
6. Otherwise: `eligible`.

`eligible` is an internal routing marker only. Return a meaningful nonempty reason. No model calls are permitted here.

---

# Category-specific business rules

## 8. Implement the three validators — `nodes.py`

Each validator accepts `state: RequestState` and returns a `dict` containing exactly `decision` and `reason`. Use `state["record"]` and `state["request_analysis"].claim_amount`. Assume the eligibility gate has passed (positive finite amount, existing record). Numeric values are floats or `None`. Do not perform another lookup or call Gemini. Follow the first matching rule; give a meaningful nonempty reason. The supplied `outcome()` helper is optional.

### 8.1 `check_repair(state: RequestState) -> dict`

1. If `recorded_cost` or `deductible` is missing or negative: `needs_review`.
2. If absolute difference between `claim_amount` and `recorded_cost` exceeds INR 100: `needs_review`. Exactly 100 is permitted.
3. If `claim_amount <= deductible`: `rejected`.
4. If `claim_amount - deductible > 5000`: `needs_review`. Exactly 5000 is permitted.
5. Otherwise `approved`.

### 8.2 `check_replacement(state: RequestState) -> dict`

1. If `stock_units` or `replacement_limit` is missing or negative, or `stock_units` is not a whole number: `needs_review`.
2. If `claim_amount > replacement_limit`: `rejected` (equality is permitted).
3. If `stock_units < 1`: `needs_review`.
4. Otherwise `approved`.

### 8.3 `check_service_fee(state: RequestState) -> dict`

1. If `visit_count` or `fee_per_visit` is missing or negative, or `visit_count` is not a whole number: `needs_review`.
2. If `service_status` is not `completed`: `rejected`.
3. If `abs(claim_amount - visit_count * fee_per_visit) > 1`: `needs_review`. Exactly 1 is permitted.
4. If `claim_amount > 2000`: `needs_review`.
5. Otherwise `approved`.

Final decision vocabulary: `approved`, `rejected`, `needs_review`. All comparisons use unrounded values. No additional payable output field is required; calculations are used only for decision-making.

---

# Graph, execution and evaluation

## 9. Implement `graph.py`

- **`route_request(state: RequestState) -> str`:** Inspect `state["decision"]` first. If it is not `eligible`, return `"write_reply"` without accessing the analysis. If `eligible`, map `request_analysis.request_type` to its corresponding validator node name.

```text
START -> triage_and_extract -> check_eligibility
  eligible              -> check_repair / check_replacement / check_service_fee  (one branch only)
  rejected / needs_review -> write_reply
  Each validator        -> write_reply -> END
```

- **`build_workflow()`:** Create `StateGraph(RequestState)`, register all six nodes using exact names above, connect `START` to `triage_and_extract`, then `triage_and_extract` to `check_eligibility`. Add conditional edges from `check_eligibility` using `route_request` and a four-entry identity mapping (three validators plus `write_reply`). Add each validator-to-`write_reply` edge and `write_reply`-to-`END`. Return `workflow.compile()`.

## 10. Run and verify

```bash
python main.py WC-1001
python main.py WC-9999
```

Valid files print request ID, analysis, decision, reason and reply. Unknown IDs print not found and use zero Gemini calls. Every successfully processed supported report makes exactly two model calls, even when the eligibility gate bypasses the category validator.

| Sample ID | Expected Python decision* |
| --- | --- |
| `WC-1001` | `approved` |
| `WC-1002` | `approved` |
| `WC-1003` | `approved` |
| `WC-1004` | `rejected` |
| `WC-1005` | `rejected` |
| `WC-1006` | `needs_review` |
| `WC-1007` | `rejected` |
| `WC-1008` | `needs_review` |

*\*Assuming the model extracts the reported facts accurately. Natural-language wording can vary; decision and reason must remain faithful.*

---

# State and grading checklist

## 11. State contract (supplied `state.py`)

| Key | Type / purpose |
| --- | --- |
| `request_id` | `str`: CLI input |
| `request_text` | `str`: original report |
| `request_analysis` | `RequestAnalysis`: extracted Pydantic model |
| `record` | `dict`: lookup result; `{}` if missing |
| `decision` | `str`: `eligible` or final decision |
| `reason` | `str`: nonempty decision explanation |
| `reply` | `str`: final Gemini response |

Nodes return partial updates that LangGraph merges into state. Access Pydantic fields using attributes (e.g. `state["request_analysis"].request_type`). Do not mutate state or discard existing keys.

## 12. Evaluation — exactly 20 checks, 60 marks

| Tests | Focus / marks |
| --- | --- |
| 01–03 | Schema, prompts, model functions / 9 |
| 04–06 | Lookup selection, missing record, typed fields / 9 |
| 07–09 | Eligibility: records, dates, amounts / 9 |
| 10–15 | Three validators: two checks each / 18 |
| 16–18 | Routing, topology, bypass and branch execution / 9 |
| 19–20 | Invalid CLI ID, offline integration / 6 |
| **TOTAL** | **60 marks** |

Each check is worth 3 marks; a check may contain several assertions. Tests are independently runnable and use offline model stand-ins rather than consuming Gemini credits. You may debug a function individually using its documented contract. The integration check requires the whole workflow.

## 13. Submission

Submit the six completed application modules in the supplied project structure. Keep data and prewritten modules intact. Exclude `.env`, credentials, cache files and instructor-only material. Reset `setup.py` placeholders before sharing. If an approved key is available, run at least one valid and one invalid request.
