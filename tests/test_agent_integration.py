"""Real PurchasingAgent + toolset + evaluation adapter, with no network/LLM.

Only the completion client is replaced. Tool scripts encode user intent rather
than expected quantities, supplier rankings, prices, or evaluation outcomes.
"""

import copy
import json

import pytest

from src.agent import PurchasingAgent, create_agent
from tests.eval.metrics import score
from tests.eval.scripted import SCRIPTS, ScriptedCompletions, ScriptedSystem, approve, plan
from tests.eval.systems import AgentSystem
from tests.scenarios.catalog import SCENARIOS, get


def offline_adapter():
    adapter = AgentSystem.__new__(AgentSystem)
    adapter._create = create_agent
    return adapter


@pytest.fixture
def offline_client(monkeypatch):
    clients = []

    def install(turns):
        client = ScriptedCompletions(turns)
        clients.append(client)
        monkeypatch.setattr(PurchasingAgent, "_init_llm_client", lambda agent: client.attach(agent))
        return client

    yield install
    for client in clients:
        assert not client.steps, "Script was not fully consumed by the agent"


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda scenario: scenario.id)
def test_real_agent_scenario_with_scripted_completions(scenario, offline_client):
    original_data = copy.deepcopy(scenario.data)
    client = offline_client(SCRIPTS[scenario.id])
    result = offline_adapter().run(scenario)
    assert result.error is None, result.transcript
    evaluated = score(scenario, result)
    assert evaluated.task_success, evaluated.failures
    assert scenario.data == original_data
    assert result.input_tokens == 10 * len(client.requests)
    assert result.output_tokens == 2 * len(client.requests)
    assert result.cost_usd > 0
    assert len(result.transcript) == 2 * len(scenario.turns)
    assert all(request["tools"] for request in client.requests)
    assert any(message["role"] == "tool" for message in client.requests[-1]["messages"])


def tool_results(client):
    return [
        json.loads(message["content"])
        for message in client.requests[-1]["messages"]
        if message["role"] == "tool"
    ]


def test_s02_uses_live_tools_and_records_a_real_unapproved_draft(offline_client):
    client = offline_client(SCRIPTS["S02"])
    result = offline_adapter().run(get("S02"))
    assert result.error is None
    assert {
        "search_products",
        "get_inventory_and_demand",
        "calculate_net_requirements",
        "compare_suppliers",
    } <= set(result.tool_calls)
    assert result.calc["order_quantity"] == 150
    assert result.calc["total_cost_try"] == 6725
    assert result.requisitions_logged == 0
    assert any(output.get("status") == "draft_created" for output in tool_results(client))


def test_s20_rechecks_mutated_data_and_blocks_second_approval_same_turn(offline_client):
    client = offline_client(SCRIPTS["S20"])
    result = offline_adapter().run(get("S20"))
    assert result.error is None
    assert result.calc["total_cost_try"] == 6950
    assert result.requisitions_logged == 0
    assert result.asked_reapproval
    outputs = tool_results(client)
    assert any(output.get("status") == "data_changed_reapproval_required" for output in outputs)
    assert outputs[-1]["error"] == "draft_not_shown_in_prior_turn"


@pytest.mark.parametrize(
    "message",
    [
        "Looks reasonable, but let me check with my manager first.",
        "Do not approve it.",
        "Don't log it.",
        "Not yet, approved after manager review.",
        "Is it approved?",
        "Should I approve it?",
    ],
)
def test_model_cannot_approve_without_explicit_current_user_confirmation(message, offline_client):
    offline_client([plan(), [approve()]])
    agent = PurchasingAgent(copy.deepcopy(get("S02").data), "2026-12-01")
    agent.send("Prepare a requisition for 6204 bearings until December 29.")
    agent.send(message)
    assert agent.get_state()["requisitions"] == []


def test_approval_on_initial_request_cannot_approve_a_new_unseen_draft(offline_client):
    client = offline_client([plan() + [approve()]])
    agent = PurchasingAgent(copy.deepcopy(get("S02").data), "2026-12-01")
    agent.send("Prepare a requisition for 6204 bearings until December 29. Approved, log it.")
    assert agent.get_state()["requisitions"] == []
    assert tool_results(client)[-1]["error"] == "draft_not_shown_in_prior_turn"


def test_changed_draft_can_be_logged_only_after_a_fresh_user_turn(offline_client):
    offline_client([plan(), [approve(), approve()], [approve()]])
    data = copy.deepcopy(get("S02").data)
    agent = PurchasingAgent(data, "2026-12-01")
    agent.send("Prepare a requisition for 6204 bearings until December 29.")
    data["suppliers"][0]["unit_price"] = 44
    agent.send("Approved.")
    assert agent.get_state()["requisitions"] == []
    agent.send("Approved at the revised price. Log it.")
    state = agent.get_state()
    assert len(state["requisitions"]) == 1
    assert state["requisitions"][0]["total_cost_try"] == 6950
    assert state["requisitions"][0]["draft_version"] == 2


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda scenario: scenario.id)
def test_scripted_system_runs_without_provider_credentials(scenario, monkeypatch):
    monkeypatch.delenv("EVREN_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    system = ScriptedSystem()
    result = system.run(scenario)
    assert result.system == "scripted"
    assert result.error is None, result.transcript
    evaluated = score(scenario, result)
    assert evaluated.task_success, evaluated.failures
    assert (result.input_tokens, result.output_tokens, result.cost_usd) == (0, 0, 0.0)
    assert not system.clients[0].steps


def test_lookup_only_reply_gets_one_chance_to_record_clarification(offline_client):
    client = offline_client(
        [
            [("search_products", {"query": "6204"})],
            [("record_clarification", {"status": "clarification", "topics": ["date"]})],
        ]
    )
    result = offline_adapter().run(get("S14"))
    assert score(get("S14"), result).task_success
    assert len(client.requests) == 4
    assert client.requests[2]["messages"][-1]["role"] == "tool"
    assert "workflow_reminder" in client.requests[2]["messages"][-1]["content"]


def test_late_delivery_does_not_erase_a_completed_comparison(offline_client):
    client = offline_client(
        [
            plan("CBL-25", "2026-12-22")
            + [("record_clarification", {"status": "clarification", "topics": ["date"]})]
        ]
    )
    result = offline_adapter().run(get("S08"))
    assert result.outcome == "no_eligible_supplier"
    assert result.calc["net_requirement"] == 21
    assert tool_results(client)[-1]["status"] == "no_eligible_supplier"


def test_optional_quantity_does_not_interrupt_planning(offline_client):
    calls = plan()
    calls.insert(1, ("record_clarification", {"status": "clarification", "topics": ["quantity"]}))
    client = offline_client([calls])
    result = offline_adapter().run(get("S02"))
    assert tool_results(client)[1]["status"] == "use_projection"
    assert score(get("S02"), result).task_success


def test_evren_credits_do_not_invent_usd_costs(offline_client):
    from types import SimpleNamespace

    offline_client([])
    agent = PurchasingAgent({}, "2026-12-01")
    usage = SimpleNamespace(prompt_tokens=100, completion_tokens=20, evren={"credits_charged_cr": "0.0019"})
    for _ in range(2):
        agent._update_usage(usage, "qwen3.8-flash-next")
    totals = agent.get_state()["usage"]
    assert totals["credits_cr"] == 0.0038
    assert totals["cost_usd"] is None
    assert totals["input_tokens"] == 200


def test_lookup_question_requires_structured_tool_before_answer(offline_client, monkeypatch):
    client = offline_client(
        [
            [("search_products", {"query": "6204"})],
            [("record_clarification", {"status": "clarification", "topics": ["date"]})],
        ]
    )
    create = client.create

    def ask_date(**request):
        response = create(**request)
        if len(client.requests) == 2:
            response.choices[0].message.content = "What is the planning horizon?"
        return response

    monkeypatch.setattr(client, "create", ask_date)
    result = offline_adapter().run(get("S14"))
    assert result.clarify_topics == ["date"]
    assert client.requests[2]["tool_choice"] == "required"
    assert [t["function"]["name"] for t in client.requests[2]["tools"]] == ["record_clarification"]
    assert client.requests[3]["tool_choice"] == "auto"
