"""Instructor-only: 20 independent offline checks (3 marks each)."""
import importlib
import os
import sys
import types
from pathlib import Path
from datetime import date
from types import SimpleNamespace

import pytest

ROOT = Path(os.getenv("RAPIDROUTE_TARGET", str(Path(__file__).resolve().parent.parent / "instructor_reference")))
sys.path.insert(0, str(ROOT))


# Offline stand-ins for external packages. Never contact Gemini in unit tests.
class FakeTool:
    def __init__(self, func):
        self.func, self.name, self.__doc__ = func, func.__name__, func.__doc__
    def invoke(self, args):
        return self.func(**args)

class FakeLLM:
    calls = []
    def __init__(self, **kwargs):
        self.kwargs = kwargs
    def with_structured_output(self, schema, **kwargs):
        self.schema = schema
        return self
    def invoke(self, prompt):
        self.calls.append(prompt)
        if hasattr(self, "schema"):
            return self.schema(vehicle_number="MH12AB1234", incident_type="late_arrival",
                               claim_value=60.0, incident_date="2026-12-08", issue_summary="Late arrival")
        return SimpleNamespace(content="Coordinator: approved based on documented delay")

class FakeCompiledGraph:
    def __init__(self, graph):
        self.graph = graph
    def invoke(self, state):
        current = dict(state)
        nodes = self.graph.nodes
        current.update(nodes["triage_and_extract"](current))
        name = self.graph.route_fn(current)
        current.update(nodes[name](current))
        current.update(nodes["write_reply"](current))
        return current

class FakeStateGraph:
    def __init__(self, state_type):
        self.state_type = state_type
        self.nodes = {}
        self.edges = []
        self.routes = []
        self.route_fn = None
    def add_node(self, name, func): self.nodes[name] = func
    def add_edge(self, src, dest): self.edges.append((src, dest))
    def add_conditional_edges(self, source, func, mapping):
        self.routes.append((source, func, mapping))
        self.route_fn = func
    def compile(self): return FakeCompiledGraph(self)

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
lg_graph.START, lg_graph.END, lg_graph.StateGraph = "__start__", "__end__", FakeStateGraph
lg.graph = lg_graph
sys.modules["langgraph"] = lg
sys.modules["langgraph.graph"] = lg_graph

for name in ("agents", "state", "tools", "nodes", "graph", "main", "setup"):
    sys.modules.pop(name, None)
agents = importlib.import_module("agents")
state = importlib.import_module("state")
tools = importlib.import_module("tools")
nodes = importlib.import_module("nodes")
graph = importlib.import_module("graph")
main = importlib.import_module("main")
setup = importlib.import_module("setup")


def analysis(kind="late_arrival", claim=60.0, date="2026-12-08"):
    return agents.IncidentAnalysis(vehicle_number="MH12AB1234", incident_type=kind,
                                  claim_value=claim, incident_date=date, issue_summary="Test")

def stub_record(monkeypatch, record):
    monkeypatch.setattr(nodes.lookup_transport_record, "invoke", lambda args: record)

def record(**overrides):
    obj = dict(vehicle_number="MH12AB1234", trip_status="completed", active=True,
               scheduled_arrival="2026-12-08T08:00:00", actual_arrival="2026-12-08T09:00:00",
               insurance_valid_until="2027-01-01", approved_fuel_litres=40.0,
               actual_fuel_litres=50.0, planned_distance_km=160.0, actual_distance_km=163.0)
    obj.update(overrides)
    return obj


def write_csv(tmp_path, text):
    file = tmp_path / "records.csv"
    file.write_text(text, encoding="utf-8")
    return file


# 1–3: interfaces, prompts, and credential setup

def test_01_pydantic_contract():
    obj = analysis()
    assert set(obj.model_dump()) == {"vehicle_number", "incident_type", "claim_value", "incident_date", "issue_summary"}
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        agents.IncidentAnalysis(vehicle_number="X", incident_type="invalid", claim_value=2, issue_summary="bad")


def test_02_candidate_prompt_completion():
    assert "FILL_IN" not in agents.ANALYSIS_PROMPT
    assert "FILL_IN" not in agents.REPLY_PROMPT
    assert "{incident_text}" in agents.ANALYSIS_PROMPT
    for name in ("{incident_text}", "{decision}", "{reason}"):
        assert name in agents.REPLY_PROMPT


def test_03_storemysecret_config_mock(tmp_path, monkeypatch):
    monkeypatch.setattr(setup, "__file__", str(tmp_path / "setup.py"))
    monkeypatch.setattr(setup, "STORE_USERNAME", "test_user")
    monkeypatch.setattr(setup, "STORE_PASSWORD", "test_pass")
    monkeypatch.setattr(setup, "STORE_DATA_NAME", "token")
    calls = []
    def fake_post(url, json, timeout):
        calls.append((url, json, timeout))
        return SimpleNamespace(text="test-only-api-key", raise_for_status=lambda: None)
    monkeypatch.setattr(setup.requests, "post", fake_post)
    setup.setup_api_key()
    assert 'GOOGLE_API_KEY="test-only-api-key"' in (tmp_path / ".env").read_text()
    assert calls[0][1]["username"] == "test_user" and calls[0][2] == 30


# 4–6: LangChain tool lookup

def test_04_latest_match_by_timestamp(tmp_path, monkeypatch):
    csv = "trip_id,vehicle_number,active,scheduled_arrival,planned_distance_km,actual_distance_km,approved_fuel_litres,actual_fuel_litres,insurance_valid_until,trip_status,actual_arrival\n"
    csv += "Z,MH12AB1234,true,2026-12-08T08:00:00,50,51,10,11,2027-01-01,completed,2026-12-08T08:30:00\n"
    csv += "A,MH12AB1234,true,2026-12-09T08:00:00,70,71,12,13,2027-01-01,completed,2026-12-09T08:30:00\n"
    csv += "B,MH12AB1234,true,2026-12-07T08:00:00,60,61,13,14,2027-01-01,completed,2026-12-07T08:30:00\n"
    monkeypatch.setattr(tools, "DATA_PATH", write_csv(tmp_path, csv))
    assert tools.lookup_transport_record.invoke({"vehicle_number": "mh12ab1234"})["trip_id"] == "A"


def test_05_missing_vehicle_returns_empty():
    assert tools.lookup_transport_record.invoke({"vehicle_number": "NONEXISTENT-000"}) == {}


def test_06_record_fields_typed():
    x = tools.lookup_transport_record.invoke({"vehicle_number": "MH12AB1234"})
    assert x["active"] is True
    assert all(isinstance(x[k], float) for k in ("planned_distance_km", "actual_distance_km", "approved_fuel_litres", "actual_fuel_litres"))
    assert isinstance(x["scheduled_arrival"], str)
    assert x["insurance_valid_until"] is None or isinstance(x["insurance_valid_until"], str)


# 7–9: late arrival

def test_07_late_missing_arrival(monkeypatch):
    stub_record(monkeypatch, record(actual_arrival=None))
    assert nodes.check_late_arrival({"incident_analysis": analysis()})["decision"] == "needs_review"
    # Invalid strings must be handled, rather than raising ValueError.
    stub_record(monkeypatch, record(actual_arrival="not-a-datetime"))
    assert nodes.check_late_arrival({"incident_analysis": analysis()})["decision"] == "needs_review"


def test_08_late_mismatch(monkeypatch):
    stub_record(monkeypatch, record())
    assert nodes.check_late_arrival({"incident_analysis": analysis(claim=90)})["decision"] == "needs_review"


def test_09_late_threshold_boundary(monkeypatch):
    stub_record(monkeypatch, record(actual_arrival="2026-12-08T08:30:00"))
    assert nodes.check_late_arrival({"incident_analysis": analysis(claim=30)})["decision"] == "rejected"
    stub_record(monkeypatch, record(actual_arrival="2026-12-08T08:31:00"))
    assert nodes.check_late_arrival({"incident_analysis": analysis(claim=31)})["decision"] == "approved"


# 10–12: breakdown

def test_10_breakdown_missing_and_status(monkeypatch):
    stub_record(monkeypatch, {})
    assert nodes.check_breakdown({"incident_analysis": analysis(kind="breakdown", claim=500)})["decision"] == "needs_review"
    stub_record(monkeypatch, record(trip_status="completed"))
    assert nodes.check_breakdown({"incident_analysis": analysis(kind="breakdown", claim=500)})["decision"] == "rejected"


def test_11_insurance_expiry(monkeypatch):
    stub_record(monkeypatch, record(trip_status="breakdown", insurance_valid_until="2026-12-07"))
    assert nodes.check_breakdown({"incident_analysis": analysis(kind="breakdown", claim=1000)})["decision"] == "needs_review"
    # Invalid insurance or incident date must not crash the workflow.
    stub_record(monkeypatch, record(trip_status="breakdown", insurance_valid_until="2026-02-30"))
    assert nodes.check_breakdown({"incident_analysis": analysis(kind="breakdown", claim=1000)})["decision"] == "needs_review"
    stub_record(monkeypatch, record(trip_status="breakdown"))
    assert nodes.check_breakdown({"incident_analysis": analysis(kind="breakdown", claim=1000, date="not-a-date")})["decision"] == "needs_review"


def test_12_repair_amount_boundary(monkeypatch):
    stub_record(monkeypatch, record(trip_status="breakdown"))
    assert nodes.check_breakdown({"incident_analysis": analysis(kind="breakdown", claim=25000)})["decision"] == "approved"
    assert nodes.check_breakdown({"incident_analysis": analysis(kind="breakdown", claim=25001)})["decision"] == "needs_review"


# 13–14: fuel

def test_13_fuel_missing_data(monkeypatch):
    stub_record(monkeypatch, record(actual_fuel_litres=None))
    assert nodes.check_fuel_variance({"incident_analysis": analysis(kind="fuel_variance", claim=10)})["decision"] == "needs_review"


def test_14_fuel_threshold_boundary(monkeypatch):
    stub_record(monkeypatch, record(actual_fuel_litres=45.0))
    assert nodes.check_fuel_variance({"incident_analysis": analysis(kind="fuel_variance", claim=5)})["decision"] == "rejected"
    stub_record(monkeypatch, record(actual_fuel_litres=45.01))
    assert nodes.check_fuel_variance({"incident_analysis": analysis(kind="fuel_variance", claim=5.01)})["decision"] == "approved"


# 15–17: graph routing and wiring

def test_15_all_route_mappings():
    for kind in ("late_arrival", "breakdown", "fuel_variance"):
        assert graph.route_by_type({"incident_analysis": analysis(kind=kind)}) == "check_" + kind


def test_16_graph_topology():
    g = graph.build_workflow().graph
    assert set(g.nodes) == {"triage_and_extract", "check_late_arrival", "check_breakdown", "check_fuel_variance", "write_reply"}
    assert ("__start__", "triage_and_extract") in g.edges
    assert ("write_reply", "__end__") in g.edges
    assert len(g.routes) == 1 and len(g.routes[0][2]) == 3
    for node in ("check_late_arrival", "check_breakdown", "check_fuel_variance"):
        assert (node, "write_reply") in g.edges


def test_17_one_branch_per_run(monkeypatch):
    count = {"late": 0, "breakdown": 0, "fuel": 0}
    monkeypatch.setattr(nodes, "analyze_incident", lambda t: analysis(kind="breakdown", claim=18000))
    monkeypatch.setattr(nodes, "generate_coordinator_reply", lambda *a: "Reply")
    monkeypatch.setattr(nodes, "check_late_arrival", lambda s: count.__setitem__("late", count["late"]+1) or {"decision":"approved", "reason":"x"})
    monkeypatch.setattr(nodes, "check_fuel_variance", lambda s: count.__setitem__("fuel", count["fuel"]+1) or {"decision":"approved", "reason":"x"})
    monkeypatch.setattr(nodes, "check_breakdown", lambda s: count.__setitem__("breakdown", count["breakdown"]+1) or {"decision":"approved", "reason":"x"})
    # Graph imported references are bound on graph import; patch there too.
    for key, value in (("check_late_arrival", nodes.check_late_arrival), ("check_breakdown", nodes.check_breakdown), ("check_fuel_variance", nodes.check_fuel_variance)):
        monkeypatch.setattr(graph, key, value)
    result = graph.build_workflow().invoke({"incident_text":"report"})
    assert result["decision"] == "approved" and count == {"late": 0, "breakdown": 1, "fuel": 0}


# 18–20: invalid input, exactly two Gemini calls, and integration

def test_18_unknown_id_skips_gemini(monkeypatch, capsys):
    monkeypatch.setattr(main, "build_workflow", lambda: (_ for _ in ()).throw(AssertionError("graph should not run")))
    assert main.process_incident("TM-9999") == {}
    assert "not found" in capsys.readouterr().out.lower()


def test_19_exactly_two_model_invocations(monkeypatch):
    FakeLLM.calls = []
    monkeypatch.setenv("GOOGLE_API_KEY", "offline-key")
    obj = agents.analyze_incident("vehicle MH12AB1234 late by 60 minutes")
    reply = agents.generate_coordinator_reply("report", obj, "approved", "delay exceeded 30 minutes")
    assert len(FakeLLM.calls) == 2
    assert isinstance(obj, agents.IncidentAnalysis) and "approved" in reply


def test_20_integration_two_llm_roles(monkeypatch):
    calls = {"extract": 0, "reply": 0}
    def fake_extract(text):
        calls["extract"] += 1
        return analysis(claim=60)
    def fake_reply(*args):
        calls["reply"] += 1
        return "Incident approved; documented delay supports decision."
    monkeypatch.setattr(nodes, "analyze_incident", fake_extract)
    monkeypatch.setattr(nodes, "generate_coordinator_reply", fake_reply)
    # No live API key used here. The model nodes are mocked, graph routing executes.
    result = main.process_incident("TM-7101")
    assert result["decision"] == "approved"
    assert result["coordinator_reply"].startswith("Incident approved")
    assert calls == {"extract": 1, "reply": 1}
