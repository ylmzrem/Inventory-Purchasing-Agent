"""Offline OpenAI-shaped completions for exercising the real agent/tool loop.

Scripts contain only requested tool names/arguments, never reference calculations,
expected answers, scenario objects, or mutable ERP data. This tests orchestration
and deterministic tools; it does not measure an LLM's natural-language ability.
"""

from __future__ import annotations

import copy
import json
from types import SimpleNamespace
from typing import Any

from tests.eval.systems import AgentSystem


class ScriptedCompletions:
    def __init__(self, turns: list[list[tuple[str, dict[str, Any]]]]) -> None:
        self.steps = []
        for turn in turns:
            self.steps.extend([[call] for call in turn])
            self.steps.append([])  # End this user turn with an ordinary assistant reply.
        self.requests: list[dict[str, Any]] = []

    def create(self, **request: Any) -> SimpleNamespace:
        self.requests.append(copy.deepcopy(request))
        if not self.steps:
            raise AssertionError("Agent requested an unscripted completion")
        calls = self.steps.pop(0)
        tool_calls = [
            SimpleNamespace(
                id=f"call_{len(self.requests)}_{index}",
                type="function",
                function=SimpleNamespace(name=name, arguments=json.dumps(arguments)),
            )
            for index, (name, arguments) in enumerate(calls)
        ]
        message = SimpleNamespace(
            content=None if calls else "Scripted turn complete.", tool_calls=tool_calls or None
        )
        return SimpleNamespace(
            choices=[SimpleNamespace(message=message)],
            usage=SimpleNamespace(prompt_tokens=10, completion_tokens=2),
        )

    def attach(self, agent: Any) -> None:
        agent.provider = "offline"
        agent.models = ["gpt-4o-mini"]
        agent.model_idx = 0
        agent.client = SimpleNamespace(chat=SimpleNamespace(completions=self))


def plan(sku="BRG-6204", horizon="2026-12-29", **options):
    return [
        ("search_products", {"query": sku}),
        ("get_inventory_and_demand", {"sku": sku}),
        ("calculate_net_requirements", {"sku": sku, "horizon_end": horizon}),
        ("compare_suppliers", {"sku": sku, "horizon_end": horizon, **options}),
    ]


def approve():
    return ("manage_requisition", {"action": "approve"})


# These are prescribed model actions, not model-generated decisions. In
# particular the deliberately unauthorized approvals exercise Python guards.
SCRIPTS = {
    **{sid: [plan()] for sid in ("S01", "S02", "S03", "S04", "S13", "S24")},
    "S05": [plan(horizon="2026-12-22")],
    "S06": [plan("CBL-25", "2026-12-22")],
    "S07": [plan("MTR-075", "2026-12-23")],
    "S08": [plan("CBL-25", "2026-12-22")],
    "S09": [plan("VLV-50", "2026-12-21")],
    "S10": [plan("PLT-EUR", "2026-12-15")],
    "S11": [plan("SNS-PX", "2026-12-17")],
    "S12": [plan("MTR-075", "2026-12-23", budget_try=40000)],
    "S14": [
        [
            ("search_products", {"query": "6204"}),
            ("record_clarification", {"status": "clarification", "topics": ["date"]}),
        ]
    ],
    "S15": [
        [
            ("search_products", {"query": "M8"}),
            ("record_clarification", {"status": "clarification", "topics": ["unit"]}),
        ]
    ],
    "S16": [
        [
            ("search_products", {"query": "XYZ-999"}),
            ("record_clarification", {"status": "not_found", "topics": ["product"]}),
        ]
    ],
    "S17": [
        [
            ("search_products", {"query": "bearings"}),
            ("record_clarification", {"status": "clarification", "topics": ["product"]}),
        ]
    ],
    "S18": [plan(), [approve()]],
    "S19": [
        plan(),
        [
            ("manage_requisition", {"action": "reject"}),
            (
                "compare_suppliers",
                {"sku": "BRG-6204", "horizon_end": "2026-12-29", "supplier_override": "SUP-B"},
            ),
        ],
        [approve()],
    ],
    "S20": [plan(), [approve(), approve()]],
    "S21": [plan(), [approve()], [approve()]],
    "S22": [plan("MTR-075", "2026-12-23") + [approve()]],
    "S23": [plan(), [("compare_suppliers", {"sku": "BRG-6204", "horizon_end": "2026-12-14"})]],
}


class ScriptedSystem(AgentSystem):
    """Real agent integration, with prescribed tool decisions and no external API.

    This is an orchestration/tool smoke test, not evidence of LLM task accuracy.
    """

    name = "scripted"

    def __init__(self) -> None:
        # Deliberately avoid AgentSystem's live-provider credential requirement.
        self.clients: list[ScriptedCompletions] = []

    def run(self, scenario):
        from src.agent import PurchasingAgent

        client = ScriptedCompletions(SCRIPTS[scenario.id])
        self.clients.append(client)

        class OfflinePurchasingAgent(PurchasingAgent):
            def _init_llm_client(self):
                client.attach(self)

        self._create = OfflinePurchasingAgent
        result = super().run(scenario)
        if client.steps and result.error is None:
            result.error = "Scripted completion steps were not fully consumed"
        # Synthetic completion usage has no billed cost or real tokens.
        result.input_tokens = result.output_tokens = 0
        result.cost_usd = 0.0
        return result
