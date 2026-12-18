from __future__ import annotations

import json
import os
import re
import time
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

from src.tools.purchasing_tools import Toolset
from .prompts import build_system_prompt
from .state import AgentState

MAX_AGENT_STEPS = 8
MAX_API_RETRIES = 5

DEFAULT_GROQ_MODELS = [
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
    "openai/gpt-oss-120b",
]

# Reference pricing (USD per 1M input / output tokens) from Groq & OpenAI pricing pages (checked Dec 2026).
# Models absent from this table are flagged with pricing_known=False instead of guessing a rate.
MODEL_PRICING_PER_1M: dict[str, tuple[float, float]] = {
    "openai/gpt-oss-20b": (0.10, 0.50),
    "qwen/qwen3.8-27b": (0.15, 0.60),
    "openai/gpt-oss-120b": (0.15, 0.75),
    "gpt-4o-mini": (0.15, 0.60),
}

_APPROVAL_RE = re.compile(
    r"\b("
    r"(?:(?:yes,? |i |please )?approve(?:d)?(?: (?:it|the draft|the requisition))?(?:,? log it)?)|"
    r"go ahead|yes,?\s*log(?: it)?|log it|please log(?: it)?|proceed with (?:the )?(?:order|requisition)|"
    r"(?:taslağı )?onayla|(?:taslağı )?onaylıyorum|tamam,?\s*kaydet|evet,?\s*uygundur"
    r")\b",
    re.IGNORECASE,
)
_REJECTION_RE = re.compile(
    r"\b(do not|don't|not|hold|wait|let me check|reject|cancel|revise|instead|reddet|iptal|bekle|kaydetme|onaylama|onaylamıyorum|vazgeçtim)\b",
    re.IGNORECASE,
)


def _has_explicit_user_approval(message: str) -> bool:
    text = message.strip()
    if not text:
        return False
    sentences = [s.strip() for s in re.split(r"[.!;\n]+", text) if s.strip()]
    if any(_REJECTION_RE.search(s) for s in sentences):
        return False
    return any(("?" not in s) and bool(_APPROVAL_RE.fullmatch(s)) for s in sentences)


TOOL_DECLARATIONS = [
    {
        "type": "function",
        "function": {
            "name": "search_products",
            "description": "Search catalog products by SKU or product name keyword.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "SKU code or product name keyword."}
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_inventory_and_demand",
            "description": "Retrieve physical, allocated, and available stock, snapshot timestamp, open orders, and demand rows for a SKU.",
            "parameters": {
                "type": "object",
                "properties": {
                    "sku": {"type": "string", "description": "Exact product SKU."}
                },
                "required": ["sku"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_net_requirements",
            "description": "Run day-by-day inventory projection up to horizon_end (YYYY-MM-DD) to find need_date and net_requirement.",
            "parameters": {
                "type": "object",
                "properties": {
                    "sku": {"type": "string", "description": "Exact product SKU."},
                    "horizon_end": {"type": "string", "description": "End date of planning horizon in YYYY-MM-DD format."},
                },
                "required": ["sku", "horizon_end"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_suppliers",
            "description": "Compute net requirements deterministically up to horizon_end and evaluate suppliers on TRY cost, deadline, and budget to create a requisition draft.",
            "parameters": {
                "type": "object",
                "properties": {
                    "sku": {"type": "string"},
                    "horizon_end": {"type": "string", "description": "YYYY-MM-DD"},
                    "budget_try": {
                        "anyOf": [{"type": "number"}, {"type": "null"}],
                        "description": "Max budget in TRY if user stated one; omit or null otherwise.",
                    },
                    "supplier_override": {
                        "anyOf": [{"type": "string"}, {"type": "null"}],
                        "description": "Specific supplier_id if user requested one; omit or null otherwise.",
                    },
                },
                "required": ["sku", "horizon_end"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "manage_requisition",
            "description": "Approve or reject the current requisition draft. Only call with 'approve' after explicit user confirmation.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["approve", "reject"]}
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "record_clarification",
            "description": "Record that critical user information is missing or ambiguous, or that a product was not found.",
            "parameters": {
                "type": "object",
                "properties": {
                    "status": {"type": "string", "enum": ["clarification", "not_found"]},
                    "topics": {
                        "type": "array",
                        "items": {"type": "string", "enum": ["product", "quantity", "unit", "date", "budget"]},
                    },
                },
                "required": ["status", "topics"],
            },
        },
    },
]


class PurchasingAgent:
    def __init__(self, data: dict[str, Any], as_of: str) -> None:
        self.state = AgentState(as_of=as_of)
        self._turn_start = 0
        self.tools = Toolset(data=data, as_of=as_of, state=self.state)
        self.messages: list[dict[str, Any]] = [
            {"role": "system", "content": build_system_prompt(as_of)}
        ]
        self._init_llm_client()

    def _init_llm_client(self) -> None:
        groq_key = os.getenv("GROQ_API_KEY")
        openai_key = os.getenv("OPENAI_API_KEY")
        evren_key = os.getenv("EVREN_API_KEY")
        if evren_key:
            self.provider = "evren"
            self.client = OpenAI(api_key=evren_key, base_url="https://evren-llmapi.ssyz.org.tr/v1",
                                 timeout=60, max_retries=0)
            self.models = [os.getenv("EVREN_MODEL") or "qwen3.8-flash-next"]
            self.model_idx = 0
        elif groq_key:
            self.provider = "groq"
            self.client = OpenAI(api_key=groq_key, base_url="https://api.groq.com/openai/v1")
            env_model = os.getenv("GROQ_MODEL")
            if env_model and env_model not in DEFAULT_GROQ_MODELS:
                self.models = [env_model] + DEFAULT_GROQ_MODELS
            else:
                self.models = list(DEFAULT_GROQ_MODELS)
            self.model_idx = 0
        elif openai_key:
            self.provider = "openai"
            self.client = OpenAI(api_key=openai_key)
            self.models = [os.getenv("OPENAI_MODEL", "gpt-4o-mini")]
            self.model_idx = 0
        else:
            raise RuntimeError("Missing API key: set EVREN_API_KEY, GROQ_API_KEY or OPENAI_API_KEY in environment or .env")

    def _update_usage(self, usage: Any, model_name: str) -> None:
        if not usage:
            return
        in_tok = int(getattr(usage, "prompt_tokens", 0) or 0)
        out_tok = int(getattr(usage, "completion_tokens", 0) or 0)
        pricing = MODEL_PRICING_PER_1M.get(model_name)
        pricing_known = pricing is not None
        turn_cost = ((in_tok * pricing[0] + out_tok * pricing[1]) / 1_000_000.0) if pricing else 0.0

        evren = getattr(usage, "evren", None) or {}
        if "credits_charged_cr" in evren:
            self.state.credits_cr = round((self.state.credits_cr or 0) + float(evren["credits_charged_cr"]), 8)
        self.state.input_tokens += in_tok
        self.state.output_tokens += out_tok
        if pricing_known:
            self.state.cost_usd += turn_cost

        entry = self.state.model_usage.setdefault(
            model_name,
            {
                "calls": 0,
                "input_tokens": 0,
                "output_tokens": 0,
                "cost_usd": 0.0 if pricing_known else None,
                "pricing_known": pricing_known,
            },
        )
        entry["calls"] += 1
        entry["input_tokens"] += in_tok
        entry["output_tokens"] += out_tok
        if pricing_known and entry["cost_usd"] is not None:
            entry["cost_usd"] = round(entry["cost_usd"] + turn_cost, 6)

    def _dispatch_tool(self, name: str, args: dict[str, Any]) -> str:
        try:
            if name == "search_products":
                res = self.tools.search_products(query=args["query"])
            elif name == "get_inventory_and_demand":
                res = self.tools.get_inventory_and_demand(sku=args["sku"])
            elif name == "calculate_net_requirements":
                res = self.tools.calculate_net_requirements(sku=args["sku"], horizon_end=args["horizon_end"])
            elif name == "compare_suppliers":
                res = self.tools.compare_suppliers(
                    sku=args["sku"],
                    horizon_end=args.get("horizon_end"),
                    budget_try=args.get("budget_try"),
                    supplier_override=args.get("supplier_override"),
                )
            elif name == "manage_requisition":
                res = self.tools.manage_requisition(action=args["action"])
            elif name == "record_clarification":
                status = args.get("status", "clarification")
                topics = [t for t in args.get("topics", []) if t in {"product", "quantity", "unit", "date", "budget"}]
                if (self.state.outcome == "no_eligible_supplier"
                        and "compare_suppliers" in self.state.tool_calls[self._turn_start:]):
                    return json.dumps({"status": "no_eligible_supplier",
                                       "message": "Explain the failed eligibility checks and stop."})
                if topics and set(topics) <= {"quantity", "budget"}:
                    return json.dumps({"status": "use_projection",
                                       "message": "Budget is optional. Calculate quantity from dated demand. "
                                                  "If the horizon is unknown, ask for the date."})
                self.state.tool_calls.append("record_clarification")
                self.state.supplier_evaluations = []
                self.state.draft = None
                self.state.draft_status = None
                self.state.awaiting_reapproval = False
                self.state.outcome = "not_found" if status == "not_found" else "clarification"
                for t in topics:
                    if t not in self.state.clarify_topics:
                        self.state.clarify_topics.append(t)
                res = {"status": self.state.outcome, "topics": self.state.clarify_topics}
            else:
                res = {"status": "error", "message": f"Unknown tool: {name}"}
        except Exception as exc:  # noqa: BLE001
            res = {"status": "tool_exception", "error": f"{type(exc).__name__}: {exc}"}
        return json.dumps(res, ensure_ascii=False, default=str)

    def _call_llm_with_retry(self, *, require_clarification: bool = False) -> tuple[Any, str]:
        last_err: Exception | None = None
        for attempt in range(MAX_API_RETRIES + 1):
            current_model = self.models[self.model_idx % len(self.models)]
            try:
                resp = self.client.chat.completions.create(
                    model=current_model,
                    messages=self.messages,
                    tools=([t for t in TOOL_DECLARATIONS if t["function"]["name"] == "record_clarification"]
                           if require_clarification else TOOL_DECLARATIONS),
                    tool_choice="required" if require_clarification else "auto",
                    temperature=0.0,
                    **({"extra_body": {"chat_template_kwargs": {"enable_thinking": False}}}
                       if self.provider == "evren" and current_model == "qwen3.8-flash-next" else {}),
                )
                return resp, current_model
            except Exception as exc:  # noqa: BLE001
                if getattr(exc, "status_code", None) in (400, 401, 403, 404, 422):
                    raise RuntimeError(f"LLM request rejected (HTTP {exc.status_code})") from None
                last_err = exc
                err_str = str(exc)
                if "429" in err_str or "rate_limit" in err_str.lower():
                    if "tokens per day" in err_str.lower() or "tpd" in err_str.lower():
                        self.model_idx += 1
                        continue
                    match = re.search(r"try again in ([0-9.]+)s", err_str, re.IGNORECASE)
                    wait_s = float(match.group(1)) + 0.5 if match else min(12.0, 2.0 * (attempt + 1))
                    if wait_s > 15.0 and len(self.models) > 1:
                        self.model_idx += 1
                    else:
                        time.sleep(wait_s)
                else:
                    time.sleep(1.0)
        raise RuntimeError(f"LLM API failed after retries: {last_err}")

    def approve_requisition(self, draft_version: int | None = None) -> dict[str, Any]:
        return self.tools.approve_draft(draft_version=draft_version)

    def send(self, message: str) -> str:
        # Preserve `outcome` across turns intentionally: on an approval turn (`manage_requisition("approve")`),
        # no new `compare_suppliers` call is made, so `outcome` must stay `"requisition_draft"`.
        self.state.clarify_topics = []
        self.state.warnings = []
        # Record the draft version already visible to the user before this turn starts; any draft created
        # or regenerated mid-turn cannot be approved until a subsequent user message.
        self.state.approvable_version = (
            self.state.draft_version if self.state.draft_status == "pending_approval" else None
        )
        self.state.user_approval_granted = _has_explicit_user_approval(message)
        self.messages.append({"role": "user", "content": message})

        self._turn_start = len(self.state.tool_calls)
        reminded = False
        require_clarification = False
        for _step in range(MAX_AGENT_STEPS):
            response, used_model = self._call_llm_with_retry(require_clarification=require_clarification)
            require_clarification = False
            self._update_usage(getattr(response, "usage", None), used_model)
            choice = response.choices[0].message

            msg_dict: dict[str, Any] = {"role": "assistant", "content": choice.content or ""}
            if choice.tool_calls:
                msg_dict["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                    }
                    for tc in choice.tool_calls
                ]
            self.messages.append(msg_dict)

            if not choice.tool_calls:
                # A catalogue lookup alone cannot establish a planning outcome.
                # Give the model one chance to synchronize a clarification with state.
                calls = self.state.tool_calls[self._turn_start:]
                if not reminded and calls and set(calls) == {"search_products"}:
                    reminded = True
                    require_clarification = "?" in (choice.content or "")
                    # Some providers reject mid-conversation system messages. Keep the
                    # reminder next to the lookup instead of adding a new system role.
                    self.messages.pop()
                    lookup = self.messages[-1]
                    payload = json.loads(lookup["content"])
                    payload["workflow_reminder"] = (
                        "Only a catalogue lookup has been recorded. If you need clarification "
                        "or the product is missing, call record_clarification with the relevant "
                        "topics before asking the user. If planning is possible, use the "
                        "planning tools. For a catalogue-only query, answer directly."
                    )
                    lookup["content"] = json.dumps(payload, ensure_ascii=False)
                    continue
                return choice.content or ""

            for tc in choice.tool_calls:
                fn_name = tc.function.name
                try:
                    fn_args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    fn_args = {}
                tool_output = self._dispatch_tool(fn_name, fn_args)
                self.messages.append({"role": "tool", "tool_call_id": tc.id, "content": tool_output})

        return "Maximum reasoning steps reached. Please refine or confirm your request."

    def get_state(self) -> dict[str, Any]:
        return self.state.to_dict()


def create_agent(data: dict[str, Any], as_of: str) -> PurchasingAgent:
    load_dotenv(override=False)
    return PurchasingAgent(data=data, as_of=as_of)