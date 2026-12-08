import ast
import os
from pathlib import Path
import nbformat
import pytest
from copy import deepcopy
from langgraph.graph.state import CompiledStateGraph
from langgraph.graph import StateGraph, START, END
from typing_extensions import TypedDict, is_typeddict
from unittest.mock import Mock
import inspect
from functools import wraps
from pprint import pformat


def expect(actual, expected, label, inputs=None):
    """Readable feedback even when pytest assertion rewriting is unavailable."""
    if actual != expected:
        details = f"{label}\nExpected: {pformat(expected, sort_dicts=False)}\nActual: {pformat(actual, sort_dicts=False)}"
        if inputs is not None:
            details += f"\nInput: {pformat(inputs, sort_dicts=False)}"
        pytest.fail(details, pytrace=False)

def expect_type(actual, expected_type, label):
    if not isinstance(actual, expected_type):
        pytest.fail(f"{label}\nExpected type: {expected_type.__name__}\nActual type: {type(actual).__name__}\nActual: {actual!r}", pytrace=False)

def run_graph(workflow, state, label):
    try:
        return workflow.invoke(state, {"recursion_limit": 20})
    except Exception as exc:
        pytest.fail(f"{label}\nExpected: successful graph execution and termination\nActual: {type(exc).__name__}: {exc}\nInput: {state!r}", pytrace=False)

# Only imports and function definitions are loaded, never scratch/demo cells.
# Load afresh for every test; syntax errors in another cell do not block valid cells.
def candidate(name):
    path = Path(os.environ.get("LANGGRAPH_NOTEBOOK", os.environ.get("RAG_NOTEBOOK", str(Path(__file__).with_name("solution_with_code.ipynb")))))
    notebook = nbformat.read(path, as_version=4)
    ns = {"__name__": "candidate"}
    definitions = []
    for cell in notebook.cells:
        if cell.cell_type != "code" or "debug" in cell.get("metadata", {}).get("tags", []):
            continue
        try:
            tree = ast.parse(cell.source)
        except SyntaxError:
            continue
        for item in tree.body:
            if isinstance(item, (ast.Import, ast.ImportFrom)):
                exec(compile(ast.Module(body=[item], type_ignores=[]), str(path), "exec"), ns)
            elif isinstance(item, ast.FunctionDef):
                definitions.append(item)
    for item in definitions:
        if item.name == name:
            exec(compile(ast.Module(body=[item], type_ignores=[]), str(path), "exec"), ns)
    if not callable(ns.get(name)):
        pytest.fail(f"{name}\nExpected: a valid callable function with the given signature\nActual: missing or invalid definition", pytrace=False)
    original = ns[name]
    @wraps(original)
    def checked(*args, **kwargs):
        try:
            return original(*args, **kwargs)
        except Exception as exc:
            pytest.fail(f"{name}\nExpected: successful function call with the specified arguments\nActual: {type(exc).__name__}: {exc}", pytrace=False)
    return checked

BASE = {'request_id': 'W-101', 'repair_cost': 42000, 'warranty_active': True, 'days_since_failure': 12, 'product_type': 'laptop', 'evidence': ['id', 'service_form', 'technician_report'], 'evidence_batches': [], 'retries': 0, 'tamper_flag': False, 'service_limit': 50000, 'service_fee': 1000}



def test_01_validate_rules():
    fn = candidate("validate_request")
    for change, reason_code in [({"repair_cost":0,"warranty_active":False,"days_since_failure":31},"invalid_cost"),({"warranty_active":False,"days_since_failure":31},"inactive_warranty"),({"days_since_failure":31},"late_request"),({"days_since_failure":-1},"late_request")]:
        s = {**deepcopy(BASE), **change}; before = deepcopy(s)
        expected = {**s, 'eligible_request': False, 'reason_code': reason_code}
        expected_snapshot = deepcopy(expected)
        expect(fn(s), expected_snapshot, 'Business rule: returned state', inputs=s)
        expect(s, before, 'Input state must not be mutated')
    for days in (0,30):
        s = {**deepcopy(BASE),"repair_cost":1,"days_since_failure":days,"reason_code":"old"}
        expected = {**s, 'eligible_request': True, 'reason_code': ''}
        expected_snapshot = deepcopy(expected)
        expect(fn(s), expected_snapshot, 'Business rule: returned state', inputs=s)

def test_02_check_documents():
    fn = candidate("check_evidence")
    for s, outstanding in [({**deepcopy(BASE),"repair_cost":50000,"evidence":["id"]},["service_form","technician_report","inspection_report"]),({**deepcopy(BASE),"product_type":"appliance","repair_cost":49999,"evidence":["service_form"]},["id","purchase_invoice"]),({**deepcopy(BASE),"outstanding":["old"]},[])]:
        before = deepcopy(s)
        expected = {**s, 'outstanding': outstanding}
        expected_snapshot = deepcopy(expected)
        expect(fn(s), expected_snapshot, 'Business rule: returned state', inputs=s)
        expect(s, before, 'Input state must not be mutated')

def test_03_retry_documents():
    fn = candidate("retry_evidence")
    s = {**deepcopy(BASE),"evidence":["id"],"evidence_batches":[["id","service_form","service_form"],["technician_report"]]}
    before = deepcopy(s)
    expected = {**s, 'evidence': ['id', 'service_form'], 'retries': 1}
    expected_snapshot = deepcopy(expected)
    expect(fn(s), expected_snapshot, 'Business rule: returned state', inputs=s)
    expect(s, before, 'Input state must not be mutated')
    s = {**s,"retries":1}
    expected = {**s, 'evidence': ['id', 'technician_report'], 'retries': 2}
    expected_snapshot = deepcopy(expected)
    expect(fn(s), expected_snapshot, 'Business rule: returned state', inputs=s)
    s = {**s,"evidence_batches":[]}
    expected = {**s, 'retries': 2}
    expected_snapshot = deepcopy(expected)
    expect(fn(s), expected_snapshot, 'Business rule: returned state', inputs=s)

def test_04_assess_claim():
    fn = candidate("assess_request")
    for change, outcome, reason_code, reimbursement in [({"tamper_flag":True,"repair_cost":100000},"review","tamper_flag",0),({"repair_cost":100000},"review","high_value",0),({},"approved","eligible",32800),({"product_type":"appliance","repair_cost":1003,"service_fee":0},"approved","eligible",902),({"service_limit":100},"approved","eligible",100),({"repair_cost":500},"approved","eligible",0),({"repair_cost":99999},"approved","eligible",50000)]:
        s={**deepcopy(BASE),**change}; before=deepcopy(s)
        expected = {**s, 'outcome': outcome, 'reason_code': reason_code, 'reimbursement': reimbursement}
        expected_snapshot = deepcopy(expected)
        expect(fn(s), expected_snapshot, 'Business rule: returned state', inputs=s)
        expect(s, before, 'Input state must not be mutated')

NAMES = ('screen', 'inspect', 'resubmit', 'evaluate', 'close')
FIELDS = {"valid": bool, "needed": int, "attempts": int, "trace": list[str]}
TraceState = TypedDict("TraceState", FIELDS, total=False)

def owned_nodes():
    def record(name):
        def node(s):
            update = {"trace": s["trace"] + [name]}
            if name == 'resubmit':
                update["attempts"] = s["attempts"] + 1
            return update
        return node
    return {name: record(name) for name in NAMES}

def owned_routers():
    return {'request_validation': lambda s: "continue" if s["valid"] else "stop",
             'evidence': lambda s: "ready" if s["attempts"] >= s["needed"] else ("resubmit" if s["attempts"] < 2 else "stop")}

def owned_builder():
    builder = StateGraph(TraceState)
    for name, node in owned_nodes().items():
        builder.add_node(name, node)
    return builder

def owned_routed_builder():
    builder = owned_builder()
    routers = owned_routers()
    builder.add_conditional_edges('screen', routers['request_validation'], {'continue': 'inspect', 'stop': 'close'})
    builder.add_conditional_edges('inspect', routers['evidence'], {'resubmit': 'resubmit', 'ready': 'evaluate', 'stop': 'close'})
    return builder

def tiny_workflow():
    schema = TypedDict("CountState", {"count": int})
    builder = StateGraph(schema)
    builder.add_node("increment", lambda s: {"count": s["count"] + 1})
    builder.add_node("double", lambda s: {"count": s["count"] * 2})
    builder.add_edge(START, "increment")
    builder.add_edge("increment", "double")
    builder.add_edge("double", END)
    return builder.compile()

def test_05_initialize_graph():
    fn = candidate('initialize_service_graph')
    builder = fn(owned_nodes(), FIELDS)
    expect_type(builder, StateGraph, "Graph initialization: return an uncompiled builder")
    expect(is_typeddict(builder.state_schema), True, "State schema must be a TypedDict")
    expect(builder.state_schema.__annotations__, FIELDS, 'State schema field names and types')
    expect(builder.state_schema.__total__, False, "State schema total=False")
    expect(sorted(builder.edges), [], "Initialization: no unconditional edges")
    expect(builder.compiled, False, "Initialization: builder must not be compiled")
    expect(sorted(builder.nodes), sorted(NAMES), 'Registered node names')
    # Exercise the registered callable and the declared state schema.
    builder.add_edge(START, 'screen')
    builder.add_edge('screen', END)
    for name in NAMES:
        if name != 'screen':
            builder.add_edge(name, END)
    result = run_graph(builder.compile(), {"valid": True, "needed": 0, "attempts": 0, "trace": []}, "Initialization: run registered node")
    expect(result, {'valid': True, 'needed': 0, 'attempts': 0, 'trace': ['screen']}, 'Registered node: resulting state')

def verify_routing(name, router_key, expected):
    fn = candidate('configure_service_routing')
    builder = owned_builder()
    routers = owned_routers()
    # Spy on real LangGraph calls, without requiring the other branch to be correct.
    spy = Mock(wraps=builder.add_conditional_edges)
    builder.add_conditional_edges = spy
    result = fn(builder, routers)
    expect(result is builder, True, "Routing: return the same input graph builder (not None or a new builder)")
    calls = []
    for call in spy.call_args_list:
        bound = inspect.signature(StateGraph.add_conditional_edges).bind(builder, *call.args, **call.kwargs)
        args = bound.arguments
        if args["source"] == name:
            calls.append((args["path"], args.get("path_map")))
    expect([(path is routers[router_key], mapping) for path, mapping in calls], [(True, expected)], f"Conditional routing for {name}: (uses supplied router, branch mapping)")

def test_06_validation_branch():
    verify_routing('screen', 'request_validation', {'continue': 'inspect', 'stop': 'close'})

def test_07_document_branch():
    verify_routing('inspect', 'evidence', {'resubmit': 'resubmit', 'ready': 'evaluate', 'stop': 'close'})

def test_08_compile_workflow():
    fn = candidate('compile_service_workflow')
    graph = fn(owned_routed_builder())
    expect_type(graph, CompiledStateGraph, "Compilation: return a compiled workflow")
    for valid, needed, trace in [(False, 0, ['screen', 'close']), (True, 0, ['screen', 'inspect', 'evaluate', 'close']), (True, 2, ['screen', 'inspect', 'resubmit', 'inspect', 'resubmit', 'inspect', 'evaluate', 'close']), (True, 3, ['screen', 'inspect', 'resubmit', 'inspect', 'resubmit', 'inspect', 'close'])]:
        initial = {"valid": valid, "needed": needed, "attempts": 0, "trace": []}
        result = run_graph(graph, initial, "Compilation: execute configured workflow")
        expect(result.get('trace'), trace, 'Workflow node execution order', inputs=initial)
        expect(result.get('attempts'), trace.count('resubmit'), 'Number of retry visits', inputs=initial)

def test_09_execute_workflow():
    fn = candidate('execute_service_workflow')
    workflow = tiny_workflow()
    for value in (3, 9):
        state = {"count": value}
        expect(fn(workflow, state), {'count': (value + 1) * 2}, 'Invocation: final state', inputs=state)
        expect(state, {'count': value}, 'Invocation: input state must not be mutated')

def test_10_track_workflow():
    fn = candidate('track_service_workflow')
    workflow = tiny_workflow()
    for value in (2, 5):
        result = fn(workflow, {"count": value})
        expect(result, [{'increment': {'count': value + 1}}, {'double': {'count': (value + 1) * 2}}], 'Streaming: ordered node updates', inputs={"count": value})
        expect_type(result, list, "Streaming: return a list of node-update dictionaries")
