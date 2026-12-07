# Warranty Service Request Workflow

AI Services | Weekly practical | 1 | Practice case study

**Duration:** 40–45 minutes · **Marks:** 30 · 10 independent tests (3 marks each)

Implement the nine functions in `solution.ipynb` without changing their signatures. Use `sample_requests.json` for sample states. No API or dataset loader is required.

## State fields

| Type | Input fields |
|---|---|
| `str` | `request_id`, `product_type` (`"laptop"` or `"appliance"`) |
| `int` | `repair_cost`, `days_since_failure`, `retries` (initially 0), `service_limit`, `service_fee` |
| `bool` | `warranty_active`, `tamper_flag` |
| `list[str]` | `evidence` |
| `list[list[str]]` | `evidence_batches` (may be empty) |

The limit, fee and retry counter are nonnegative. Output fields are defined in each task and may be absent initially.

**Tasks 1–4:** Return a new dictionary preserving all input fields, with only the specified fields added or updated. Do not mutate the input or its lists. Strings are case-sensitive.

## Python business logic

### 1. `validate_request(state)` — 3 marks

Apply the first matching condition below. Update `eligible_request` (bool) and `reason_code` (str).

| Condition | `eligible_request` | `reason_code` |
|---|---|---|
| `repair_cost <= 0` | `False` | `"invalid_cost"` |
| `warranty_active` is false | `False` | `"inactive_warranty"` |
| `days_since_failure` outside 0–30 inclusive | `False` | `"late_request"` |
| Otherwise | `True` | `""` |

### 2. `check_evidence(state)` — 3 marks

Required items, in order: `"id"`, `"service_form"`, then `"technician_report"` for `laptop` or `"purchase_invoice"` for `appliance`. Append `"inspection_report"` if `repair_cost >= 50000`.

Compare with `evidence`. Update `outstanding` (`list[str]`) with missing items in required order, or `[]` if none. Ignore extra items.

### 3. `retry_evidence(state)` — 3 marks

Select the batch at index `retries` from `evidence_batches` (use an empty batch if unavailable). Append to `evidence`, removing duplicates while preserving first occurrence order. Increment `retries` by 1 even if the batch is empty.

Update only `evidence` (`list[str]`) and `retries` (`int`). The supplied router handles the retry limit.

### 4. `assess_request(state)` — 3 marks

Apply the first matching condition. Update `outcome` (str), `reason_code` (str) and `reimbursement` (int).

| Condition | `outcome` | `reason_code` | `reimbursement` |
|---|---|---|---|
| `tamper_flag` is true | `"review"` | `"tamper_flag"` | 0 |
| `repair_cost >= 100000` | `"review"` | `"high_value"` | 0 |
| Otherwise | `"approved"` | `"eligible"` | Calculated amount |

**Rates:** `laptop` = 80%; `appliance` = 90%.

**Formula (rate = 80 or 90):**

Net cost = max(0, repair_cost − service_fee)

Reimbursement = min(service_limit, floor(net cost × rate ÷ 100))

A zero amount can still be approved.

Example: laptop, cost 12,345, fee 500, limit 12,000 → `reimbursement = 9476` (assuming no review flag).

## LangGraph workflow

Tasks 5–9 receive their own supplied graph objects, schemas or callables; do not depend on other candidate functions.

### 5. `initialize_service_graph(service_nodes, request_fields)` — 3 marks

Create a `TypedDict` from the supplied field/type mapping `request_fields` with `total=False`. Hint: name it `WorkflowState`. Create a `StateGraph` and register the supplied nodes: `screen`, `inspect`, `resubmit`, `evaluate`, `close`.

Return the uncompiled builder. Do not add edges yet.

### 6. `configure_service_routing(service_graph, service_routers)` — 6 marks

Configure two conditional edges using the callables in `service_routers`. Route based on their return values:

- After `screen`, use router `"request_validation"`: `"continue"` → `inspect`; `"stop"` → `close`.
- After `inspect`, use router `"evidence"`: `"resubmit"` → `resubmit`; `"ready"` → `evaluate`; `"stop"` → `close`.

Return the same builder without compiling. Each router mapping is worth 3 marks. Hint: `add_conditional_edges`.

### 7. `compile_service_workflow(service_graph)` — 3 marks

Add the normal edges to the already routed graph: `START` → `screen`, `resubmit` → `inspect`, `evaluate` → `close`, `close` → `END`. Use the imported START/END constants. The supplied routers allow up to two retries and stop if items are still missing; readiness takes priority.

Return the compiled workflow.

### 8. `execute_service_workflow(service_workflow, request_state)` — 3 marks

Invoke the supplied compiled workflow with the given state. Return the final state dictionary without modifying the input.

### 9. `track_service_workflow(service_workflow, request_state)` — 3 marks

Stream the supplied workflow in `"updates"` mode. Return a list of all node-update dictionaries in order, including repeated visits. Example shape: `[{"node_a": {"count": 2}}, {"node_b": {"count": 4}}]`.

## Testing and submission

Run the import cell and individual function cells. You may use your own scratch cells to debug. Keep required imports and implementation in the designated cells. Use Show Instruction and click Run Test for expected/actual feedback; each test is independent. Submit through the portal.

## Complete workflow example

After completing all nine functions, run the final notebook cell. This sample uses two retries before approval. The cell is for manual verification only; Run Test still grades each function independently.

**Input**

```python
{
  'request_id': 'W-202',
  'repair_cost': 65000,
  'warranty_active': True,
  'days_since_failure': 6,
  'product_type': 'laptop',
  'evidence': ['id'],
  'evidence_batches': [['service_form', 'technician_report'], ['inspection_report']],
  'retries': 0,
  'tamper_flag': False,
  'service_limit': 50000,
  'service_fee': 750,
}
```

**Expected final state**

```python
{
  'request_id': 'W-202',
  'repair_cost': 65000,
  'warranty_active': True,
  'days_since_failure': 6,
  'product_type': 'laptop',
  'evidence': ['id', 'service_form', 'technician_report', 'inspection_report'],
  'evidence_batches': [['service_form', 'technician_report'], ['inspection_report']],
  'retries': 2,
  'tamper_flag': False,
  'service_limit': 50000,
  'service_fee': 750,
  'eligible_request': True,
  'reason_code': 'eligible',
  'outstanding': [],
  'outcome': 'approved',
  'reimbursement': 50000,
}
```

**Expected node execution sequence**

```python
[
  'screen', 'inspect', 'resubmit', 'inspect',
  'resubmit', 'inspect', 'evaluate', 'close'
]
```

Dictionary key order may vary; values must match.
