"""Instructor-only: 20 independent offline checks (3 marks each)."""
import importlib
import os
import sys
import types
from pathlib import Path
from types import SimpleNamespace

import pytest

BASE_DIR = Path(__file__).resolve().parent
ROOT = Path(os.getenv("WARRANTYCARE_TARGET", str(BASE_DIR / "solved_files")))
sys.path.insert(0, str(ROOT))


# Offline stand-ins for external packages so unit tests never contact Gemini.
class FakeTool:
    def __init__(self, func):
        self.func = func
        self.name = func.__name__
        self.__doc__ = func.__doc__

    def invoke(self, args):
        return self.func(**args)


class FakeLLM:
    calls = []

    def __init__(self, **kwargs):
        self.kwargs = kwargs

    def with_structured_output(self, schema, **kwargs):
        self.schema = schema
        self.structured_kwargs = kwargs
        return self

    def invoke(self, prompt):
        self.calls.append(prompt)
        if hasattr(self, "schema"):
            return self.schema(
                warranty_id="AC-101",
                request_type="repair",
                claim_amount=4500.0,
                event_date="2026-12-08",
                issue_summary="Repair invoice for INR 4500",
            )
        return SimpleNamespace(content="WarrantyCare: approved based on eligible repair claim.")


class FakeCompiledGraph:
    def __init__(self, graph):
        self.graph = graph

    def invoke(self, state):
        current = dict(state)
        nodes_map = self.graph.nodes
        current.update(nodes_map["triage_and_extract"](current))
        current.update(nodes_map["check_eligibility"](current))
        next_node = self.graph.route_fn(current)
        if next_node != "write_reply":
            current.update(nodes_map[next_node](current))
        current.update(nodes_map["write_reply"](current))
        return current


class FakeStateGraph:
    def __init__(self, state_type):
        self.state_type = state_type
        self.nodes = {}
        self.edges = []
        self.routes = []
        self.route_fn = None

    def add_node(self, name, func):
        self.nodes[name] = func

    def add_edge(self, src, dest):
        self.edges.append((src, dest))

    def add_conditional_edges(self, source, func, mapping):
        self.routes.append((source, func, mapping))
        self.route_fn = func

    def compile(self):
        return FakeCompiledGraph(self)


core = types.ModuleType("langchain_core")
core_tools = types.ModuleType("langchain_core.tools")
core_tools.tool = FakeTool
core.tools = core_tools
sys.modules["langchain_core"] = core
sys.modules["langchain_core.tools"] = core_tools

genai = types.ModuleType("langchain_google_genai")
genai.ChatGoogleGenerativeAI = FakeLLM
sys.modules["langchain_google_genai"] = genai

lg = types.ModuleType("langgraph")
lg_graph = types.ModuleType("langgraph.graph")
lg_graph.START = "__start__"
lg_graph.END = "__end__"
lg_graph.StateGraph = FakeStateGraph
lg.graph = lg_graph
sys.modules["langgraph"] = lg
sys.modules["langgraph.graph"] = lg_graph

for mod_name in ("agents", "state", "tools", "nodes", "graph", "main"):
    sys.modules.pop(mod_name, None)

agents = importlib.import_module("agents")
state = importlib.import_module("state")
tools = importlib.import_module("tools")
nodes = importlib.import_module("nodes")
graph = importlib.import_module("graph")
main = importlib.import_module("main")

if not tools.DATA_PATH.exists() and (BASE_DIR / "data" / "warranty_records.csv").exists():
    tools.DATA_PATH = BASE_DIR / "data" / "warranty_records.csv"
if not main.DATA_DIR.exists() and (BASE_DIR / "data" / "requests").exists():
    main.DATA_DIR = BASE_DIR / "data" / "requests"


def make_analysis(
    warranty_id="AC-101",
    request_type="repair",
    claim_amount=4500.0,
    event_date="2026-12-08",
    issue_summary="Test request",
):
    return agents.RequestAnalysis(
        warranty_id=warranty_id,
        request_type=request_type,
        claim_amount=claim_amount,
        event_date=event_date,
        issue_summary=issue_summary,
    )


def make_record(**overrides):
    obj = dict(
        record_id="R-NEW",
        warranty_id="AC-101",
        revision_date="2026-12-01",
        active=True,
        valid_from="2026-01-01",
        valid_until="2026-12-31",
        recorded_cost=4500.0,
        deductible=500.0,
        stock_units=2.0,
        replacement_limit=8000.0,
        visit_count=2.0,
        fee_per_visit=600.0,
        service_status="completed",
    )
    obj.update(overrides)
    return obj


def stub_lookup(monkeypatch, record):
    monkeypatch.setattr(nodes.lookup_record, "invoke", lambda args: record)


def write_csv(tmp_path, text):
    file = tmp_path / "warranty_records.csv"
    file.write_text(text, encoding="utf-8")
    return file


# 01-03: schema, prompts, and model functions

def test_01_pydantic_contract():
    obj = make_analysis()
    assert set(obj.model_dump()) == {
        "warranty_id",
        "request_type",
        "claim_amount",
        "event_date",
        "issue_summary",
    }
    optional = agents.RequestAnalysis(
        warranty_id="AC-101",
        request_type="replacement",
        issue_summary="Optional fields omitted",
    )
    assert optional.claim_amount is None
    assert optional.event_date is None
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        agents.RequestAnalysis(
            warranty_id="AC-101",
            request_type="invalid_type",
            issue_summary="Bad type",
        )


def test_02_prompt_placeholders():
    assert "TODO" not in agents.ANALYSIS_PROMPT
    assert "FILL_IN" not in agents.ANALYSIS_PROMPT
    assert "{request_text}" in agents.ANALYSIS_PROMPT
    for req_type in ("repair", "replacement", "service_fee"):
        assert req_type in agents.ANALYSIS_PROMPT
    for field_name in ("warranty_id", "request_type", "claim_amount", "event_date", "issue_summary"):
        assert field_name in agents.ANALYSIS_PROMPT
    for placeholder in ("{request_text}", "{request_analysis}", "{decision}", "{reason}"):
        assert placeholder in agents.REPLY_PROMPT


def test_03_model_functions_and_env(monkeypatch):
    FakeLLM.calls = []
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setattr(agents, "load_dotenv", lambda: None)
    with pytest.raises(RuntimeError):
        agents._get_llm()

    monkeypatch.setenv("GOOGLE_API_KEY", "offline-test-key")
    assert agents.MODEL_NAME == "gemini-3.5-flash-lite"
    obj = agents.analyze_request("WarrantyCare request WC-1001. Repair INR 4500.")
    reply = agents.generate_reply("report", obj, "approved", "Within repair limits")
    assert isinstance(obj, agents.RequestAnalysis)
    assert isinstance(reply, str) and "approved" in reply
    assert len(FakeLLM.calls) == 2


# 04-06: CSV lookup selection, missing record, and typed fields

def test_04_lookup_latest_valid_revision(tmp_path, monkeypatch):
    csv_text = (
        "record_id,warranty_id,revision_date,active,valid_from,valid_until,"
        "recorded_cost,deductible,stock_units,replacement_limit,visit_count,fee_per_visit,service_status\n"
        "R-1,AC-101,2026-10-01,true,2026-01-01,2026-12-31,4500,500,2,8000,2,600,completed\n"
        "R-2,AC-101,invalid,true,2026-01-01,2026-12-31,4500,500,2,8000,2,600,completed\n"
        "R-3,AC-101,2026-12-05,false,2026-01-01,2026-12-31,4500,500,2,8000,2,600,completed\n"
        "R-4,AC-101,2026-12-05,true,2026-01-01,2026-12-31,4500,500,2,8000,2,600,completed\n"
    )
    monkeypatch.setattr(tools, "DATA_PATH", write_csv(tmp_path, csv_text))
    selected = tools.lookup_record.invoke({"warranty_id": " ac-101 "})
    assert selected["record_id"] == "R-3"
    assert selected["warranty_id"] == "AC-101"
    assert selected["active"] is False


def test_05_lookup_missing_returns_empty(tmp_path, monkeypatch):
    assert tools.lookup_record.invoke({"warranty_id": "NONEXISTENT-999"}) == {}
    csv_text = (
        "record_id,warranty_id,revision_date,active,valid_from,valid_until,"
        "recorded_cost,deductible,stock_units,replacement_limit,visit_count,fee_per_visit,service_status\n"
        "R-BAD,AC-999,not-a-date,true,2026-01-01,2026-12-31,4500,500,2,8000,2,600,completed\n"
    )
    monkeypatch.setattr(tools, "DATA_PATH", write_csv(tmp_path, csv_text))
    assert tools.lookup_record.invoke({"warranty_id": "AC-999"}) == {}


def test_06_lookup_typed_fields(tmp_path, monkeypatch):
    csv_text = (
        "record_id,warranty_id,revision_date,active,valid_from,valid_until,"
        "recorded_cost,deductible,stock_units,replacement_limit,visit_count,fee_per_visit,service_status\n"
        "R-TYPED,AC-200,2026-12-01,YES,,2026-12-31,,500,bad,inf,2,nan,completed\n"
    )
    monkeypatch.setattr(tools, "DATA_PATH", write_csv(tmp_path, csv_text))
    res = tools.lookup_record.invoke({"warranty_id": "ac-200"})
    assert res["active"] is True
    assert res["valid_from"] is None
    assert res["valid_until"] == "2026-12-31"
    assert res["recorded_cost"] is None
    assert res["deductible"] == 500.0
    assert res["stock_units"] is None
    assert res["visit_count"] == 2.0
    assert res["fee_per_visit"] is None


# 07-09: shared eligibility gate

def test_07_eligibility_record_and_active(monkeypatch):
    stub_lookup(monkeypatch, {})
    res_missing = nodes.check_eligibility({"request_analysis": make_analysis()})
    assert res_missing["record"] == {}
    assert res_missing["decision"] == "needs_review"
    assert res_missing["reason"]

    stub_lookup(monkeypatch, make_record(active=False))
    res_inactive = nodes.check_eligibility({"request_analysis": make_analysis()})
    assert res_inactive["decision"] == "rejected"
    assert res_inactive["reason"]


def test_08_eligibility_dates(monkeypatch):
    stub_lookup(monkeypatch, make_record(valid_from="2026-12-10", valid_until="2026-12-01"))
    assert nodes.check_eligibility({"request_analysis": make_analysis()})["decision"] == "needs_review"

    stub_lookup(monkeypatch, make_record(valid_until="2026-02-30"))
    assert nodes.check_eligibility({"request_analysis": make_analysis()})["decision"] == "needs_review"

    stub_lookup(monkeypatch, make_record())
    assert nodes.check_eligibility({"request_analysis": make_analysis(event_date=None)})["decision"] == "needs_review"
    assert nodes.check_eligibility({"request_analysis": make_analysis(event_date="2027-01-01")})["decision"] == "rejected"
    assert nodes.check_eligibility({"request_analysis": make_analysis(event_date="2026-01-01")})["decision"] == "eligible"
    assert nodes.check_eligibility({"request_analysis": make_analysis(event_date="2026-12-31")})["decision"] == "eligible"


def test_09_eligibility_amount_and_eligible(monkeypatch):
    stub_lookup(monkeypatch, make_record())
    assert nodes.check_eligibility({"request_analysis": make_analysis(claim_amount=None)})["decision"] == "needs_review"
    assert nodes.check_eligibility({"request_analysis": make_analysis(claim_amount=0.0)})["decision"] == "needs_review"
    assert nodes.check_eligibility({"request_analysis": make_analysis(claim_amount=-10.0)})["decision"] == "needs_review"
    assert nodes.check_eligibility({"request_analysis": make_analysis(claim_amount=float("inf"))})["decision"] == "needs_review"

    res_ok = nodes.check_eligibility({"request_analysis": make_analysis(claim_amount=4500.0)})
    assert res_ok["decision"] == "eligible"
    assert res_ok["reason"]


# 10-15: three category validators (two checks each)

def test_10_repair_missing_negative_and_mismatch():
    state_missing = {"record": make_record(recorded_cost=None), "request_analysis": make_analysis(claim_amount=4500.0)}
    assert nodes.check_repair(state_missing)["decision"] == "needs_review"

    state_negative = {"record": make_record(deductible=-1.0), "request_analysis": make_analysis(claim_amount=4500.0)}
    assert nodes.check_repair(state_negative)["decision"] == "needs_review"

    state_diff_over = {"record": make_record(recorded_cost=4500.0), "request_analysis": make_analysis(claim_amount=4601.0)}
    assert nodes.check_repair(state_diff_over)["decision"] == "needs_review"

    state_diff_exact = {"record": make_record(recorded_cost=4500.0), "request_analysis": make_analysis(claim_amount=4600.0)}
    assert nodes.check_repair(state_diff_exact)["decision"] == "approved"


def test_11_repair_deductible_and_cap_boundaries():
    state_eq_ded = {"record": make_record(recorded_cost=500.0, deductible=500.0), "request_analysis": make_analysis(claim_amount=500.0)}
    assert nodes.check_repair(state_eq_ded)["decision"] == "rejected"

    state_cap_exact = {"record": make_record(recorded_cost=5500.0, deductible=500.0), "request_analysis": make_analysis(claim_amount=5500.0)}
    assert nodes.check_repair(state_cap_exact)["decision"] == "approved"

    state_cap_over = {"record": make_record(recorded_cost=5501.0, deductible=500.0), "request_analysis": make_analysis(claim_amount=5501.0)}
    assert nodes.check_repair(state_cap_over)["decision"] == "needs_review"


def test_12_replacement_missing_negative_whole():
    state_none = {
        "record": make_record(stock_units=None),
        "request_analysis": make_analysis(request_type="replacement", claim_amount=5000.0),
    }
    assert nodes.check_replacement(state_none)["decision"] == "needs_review"

    state_frac = {
        "record": make_record(stock_units=1.5),
        "request_analysis": make_analysis(request_type="replacement", claim_amount=5000.0),
    }
    assert nodes.check_replacement(state_frac)["decision"] == "needs_review"

    state_neg_limit = {
        "record": make_record(replacement_limit=-10.0),
        "request_analysis": make_analysis(request_type="replacement", claim_amount=5000.0),
    }
    assert nodes.check_replacement(state_neg_limit)["decision"] == "needs_review"


def test_13_replacement_limit_and_stock_boundaries():
    state_over_limit = {
        "record": make_record(stock_units=2.0, replacement_limit=8000.0),
        "request_analysis": make_analysis(request_type="replacement", claim_amount=8001.0),
    }
    assert nodes.check_replacement(state_over_limit)["decision"] == "rejected"

    state_zero_stock = {
        "record": make_record(stock_units=0.0, replacement_limit=8000.0),
        "request_analysis": make_analysis(request_type="replacement", claim_amount=8000.0),
    }
    assert nodes.check_replacement(state_zero_stock)["decision"] == "needs_review"

    state_exact_limit = {
        "record": make_record(stock_units=1.0, replacement_limit=8000.0),
        "request_analysis": make_analysis(request_type="replacement", claim_amount=8000.0),
    }
    assert nodes.check_replacement(state_exact_limit)["decision"] == "approved"


def test_14_service_fee_missing_whole_and_status():
    state_none = {
        "record": make_record(visit_count=None),
        "request_analysis": make_analysis(request_type="service_fee", claim_amount=1200.0),
    }
    assert nodes.check_service_fee(state_none)["decision"] == "needs_review"

    state_frac = {
        "record": make_record(visit_count=1.5),
        "request_analysis": make_analysis(request_type="service_fee", claim_amount=900.0),
    }
    assert nodes.check_service_fee(state_frac)["decision"] == "needs_review"

    state_pending = {
        "record": make_record(service_status="pending"),
        "request_analysis": make_analysis(request_type="service_fee", claim_amount=1200.0),
    }
    assert nodes.check_service_fee(state_pending)["decision"] == "rejected"


def test_15_service_fee_math_and_cap_boundaries():
    state_diff_over = {
        "record": make_record(visit_count=2.0, fee_per_visit=600.0, service_status="completed"),
        "request_analysis": make_analysis(request_type="service_fee", claim_amount=1202.0),
    }
    assert nodes.check_service_fee(state_diff_over)["decision"] == "needs_review"

    state_diff_exact = {
        "record": make_record(visit_count=2.0, fee_per_visit=600.0, service_status="completed"),
        "request_analysis": make_analysis(request_type="service_fee", claim_amount=1201.0),
    }
    assert nodes.check_service_fee(state_diff_exact)["decision"] == "approved"

    state_cap_exact = {
        "record": make_record(visit_count=2.0, fee_per_visit=1000.0, service_status="completed"),
        "request_analysis": make_analysis(request_type="service_fee", claim_amount=2000.0),
    }
    assert nodes.check_service_fee(state_cap_exact)["decision"] == "approved"

    state_cap_over = {
        "record": make_record(visit_count=2.0, fee_per_visit=1000.5, service_status="completed"),
        "request_analysis": make_analysis(request_type="service_fee", claim_amount=2001.0),
    }
    assert nodes.check_service_fee(state_cap_over)["decision"] == "needs_review"


# 16-18: routing, topology, bypass, and branch execution

def test_16_route_request_mappings_and_bypass():
    assert graph.route_request({"decision": "rejected"}) == "write_reply"
    assert graph.route_request({"decision": "needs_review"}) == "write_reply"
    for req_type in ("repair", "replacement", "service_fee"):
        res = graph.route_request({
            "decision": "eligible",
            "request_analysis": make_analysis(request_type=req_type),
        })
        assert res == f"check_{req_type}"


def test_17_graph_topology():
    g = graph.build_workflow().graph
    assert set(g.nodes) == {
        "triage_and_extract",
        "check_eligibility",
        "check_repair",
        "check_replacement",
        "check_service_fee",
        "write_reply",
    }
    assert ("__start__", "triage_and_extract") in g.edges
    assert ("triage_and_extract", "check_eligibility") in g.edges
    assert ("write_reply", "__end__") in g.edges
    assert len(g.routes) == 1
    assert g.routes[0][0] == "check_eligibility"
    assert set(g.routes[0][2]) == {"check_repair", "check_replacement", "check_service_fee", "write_reply"}
    for validator in ("check_repair", "check_replacement", "check_service_fee"):
        assert (validator, "write_reply") in g.edges


def test_18_branch_execution_and_bypass(monkeypatch):
    counts = {"repair": 0, "replacement": 0, "service_fee": 0, "reply": 0}
    monkeypatch.setattr(nodes, "analyze_request", lambda text: make_analysis(request_type="replacement", claim_amount=5000.0))
    monkeypatch.setattr(nodes, "generate_reply", lambda *args: counts.__setitem__("reply", counts["reply"] + 1) or "Reply")
    stub_lookup(monkeypatch, make_record())

    def wrap_validator(key, orig_fn):
        def wrapped(s):
            counts[key] += 1
            return orig_fn(s)
        return wrapped

    monkeypatch.setattr(graph, "check_repair", wrap_validator("repair", nodes.check_repair))
    monkeypatch.setattr(graph, "check_replacement", wrap_validator("replacement", nodes.check_replacement))
    monkeypatch.setattr(graph, "check_service_fee", wrap_validator("service_fee", nodes.check_service_fee))

    res_eligible = graph.build_workflow().invoke({"request_text": "replacement request"})
    assert res_eligible["decision"] == "approved"
    assert counts == {"repair": 0, "replacement": 1, "service_fee": 0, "reply": 1}

    counts_bypass = {"repair": 0, "replacement": 0, "service_fee": 0, "reply": 0}
    stub_lookup(monkeypatch, make_record(active=False))
    monkeypatch.setattr(nodes, "generate_reply", lambda *args: counts_bypass.__setitem__("reply", counts_bypass["reply"] + 1) or "Rejected reply")
    monkeypatch.setattr(graph, "check_replacement", lambda s: counts_bypass.__setitem__("replacement", counts_bypass["replacement"] + 1) or {})

    res_bypass = graph.build_workflow().invoke({"request_text": "inactive replacement request"})
    assert res_bypass["decision"] == "rejected"
    assert counts_bypass == {"repair": 0, "replacement": 0, "service_fee": 0, "reply": 1}


# 19-20: invalid CLI ID and offline integration

def test_19_invalid_cli_id_skips_gemini(monkeypatch, capsys):
    def fail_build():
        raise AssertionError("graph should not be constructed for unknown ID")

    monkeypatch.setattr(main, "build_workflow", fail_build)
    assert main.process_request("WC-9999") == {}
    assert "not found" in capsys.readouterr().out.lower()
    assert main.process_request("BAD-ID") == {}
    assert "not found" in capsys.readouterr().out.lower()


def test_20_offline_integration(monkeypatch):
    calls = {"extract": 0, "reply": 0}

    def fake_extract(text):
        calls["extract"] += 1
        return make_analysis(warranty_id="AC-101", request_type="repair", claim_amount=4500.0, event_date="2026-12-08")

    def fake_reply(request_text, request_analysis, decision, reason):
        calls["reply"] += 1
        return f"WarrantyCare decision: {decision}. Reason: {reason}."

    monkeypatch.setattr(nodes, "analyze_request", fake_extract)
    monkeypatch.setattr(nodes, "generate_reply", fake_reply)

    result = main.process_request("WC-1001")
    assert result["decision"] == "approved"
    assert result["record"]["record_id"] == "R-NEW"
    assert result["reply"].startswith("WarrantyCare decision: approved.")
    assert calls == {"extract": 1, "reply": 1}
