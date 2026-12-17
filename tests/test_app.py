"""UI integration checks use actual purchasing tools and isolated sessions."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app.py"


@pytest.fixture
def app(monkeypatch):
    monkeypatch.delenv("EVREN_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    # A local .env must not turn these deterministic tests into API calls.
    monkeypatch.setattr("dotenv.load_dotenv", lambda **kwargs: None)
    ui = AppTest.from_file(str(APP)).run()
    assert not ui.exception
    return ui


def button(app, label):
    return next(item for item in app.button if item.label == label)


def prepare(app, scenario="S02"):
    next(item for item in app.selectbox if item.label == "Örnek veri seti").select(scenario).run()
    button(app, "İhtiyacı hesapla ve taslak hazırla").click().run()
    assert not app.exception
    return app.session_state.workspace


def test_keyless_no_order_and_reset(app):
    workspace = prepare(app, "S01")
    assert workspace["state"].outcome == "no_order"
    assert not workspace["state"].requisitions
    assert not any("taslağını onayla" in item.label for item in app.button)
    assert workspace["trace"]
    button(app, "Oturumu sıfırla").click().run()
    assert not app.session_state.workspace["trace"]
    assert app.session_state.workspace["state"].outcome is None


def test_approval_records_once_and_rejection_blocks(app):
    workspace = prepare(app)
    assert workspace["state"].draft_status == "pending_approval"
    button(app, "v1 taslağını onayla").click().run()
    assert not app.exception
    state = app.session_state.workspace["state"]
    assert state.draft_status == "approved"
    assert len(state.requisitions) == 1
    assert state.requisitions[0]["status"] == "TEST_LOGGED"
    app.run()
    assert len(app.session_state.workspace["state"].requisitions) == 1
    button(app, "Oturumu sıfırla").click().run()
    button(app, "İhtiyacı hesapla ve taslak hazırla").click().run()
    button(app, "Taslağı reddet").click().run()
    assert app.session_state.workspace["state"].draft_status == "rejected"
    assert not app.session_state.workspace["state"].requisitions
    assert not any("taslağını onayla" in item.label for item in app.button)


def test_s20_changes_require_second_version_approval(app):
    workspace = prepare(app, "S20")
    assert workspace["state"].draft["total_cost_try"] == 6725
    button(app, "S20 fiyat değişikliğini uygula").click().run()
    button(app, "v1 taslağını onayla").click().run()
    assert not app.exception
    state = app.session_state.workspace["state"]
    assert state.draft_version == 2
    assert state.draft["total_cost_try"] == 6950
    assert state.awaiting_reapproval
    assert not state.requisitions
    button(app, "v2 taslağını onayla").click().run()
    assert len(app.session_state.workspace["state"].requisitions) == 1
    assert app.session_state.workspace["state"].requisitions[0]["total_cost_try"] == 6950


def test_scenario_switch_isolates_data_and_state(app):
    prepare(app, "S20")
    button(app, "S20 fiyat değişikliğini uygula").click().run()
    next(item for item in app.selectbox if item.label == "Örnek veri seti").select("S02").run()
    assert app.session_state.workspace["state"].draft is None
    next(item for item in app.selectbox if item.label == "Örnek veri seti").select("S20").run()
    assert not app.session_state.workspace["price_changed"]
    supplier = app.session_state.workspace["data"]["suppliers"][0]
    assert supplier["unit_price"] == 42.5


@pytest.mark.parametrize("key_name", ["OPENAI_API_KEY", "EVREN_API_KEY"])
def test_configured_chat_uses_agent_and_handles_failure(monkeypatch, key_name):
    from src.agent.state import AgentState
    from src.tools.purchasing_tools import Toolset

    class StubProviderAgent:
        def __init__(self, data, as_of):
            self.state = AgentState(as_of)
            self.tools = Toolset(data, as_of, self.state)
            self.messages = []

        def send(self, message):
            self.messages.append({"role": "user", "content": message})
            if message == "failure":
                raise RuntimeError("provider unavailable")
            return "Provider response fixture"

    for name in ("OPENAI_API_KEY", "EVREN_API_KEY", "GROQ_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv(key_name, "test-key")
    monkeypatch.setattr("dotenv.load_dotenv", lambda **kwargs: None)
    monkeypatch.setattr("src.agent.orchestrator.create_agent", StubProviderAgent)
    ui = AppTest.from_file(str(APP)).run()
    ui.radio[0].set_value("LLM sohbet").run()
    assert not ui.exception
    ui.chat_input[0].set_value("Plan request").run()
    assert not ui.exception
    assert ui.session_state.workspace["messages"][-1]["content"] == "Provider response fixture"
    ui.chat_input[0].set_value("failure").run()
    assert not ui.exception
    assert any("Sağlayıcı isteği tamamlanamadı" in error.value for error in ui.error)
    assert all("provider unavailable" not in error.value for error in ui.error)


def test_evaluation_isolated_from_displayed_draft(app, monkeypatch):
    from tests.run_evaluation import run

    outputs = []

    def capture(systems, ids, out_root):
        outputs.append(out_root)
        return run(systems, ids, out_root=out_root)

    monkeypatch.setattr("tests.run_evaluation.run", capture)
    prepare(app)
    button(app, "Çevrimdışı testleri çalıştır").click().run(timeout=10)
    assert not app.exception
    workspace = app.session_state.workspace
    assert workspace["state"].draft_status == "pending_approval"
    assert not workspace["state"].requisitions
    assert len(workspace["report"]["scores"]["scripted"]) == 24
    assert len(workspace["report"]["scores"]["baseline"]) == 13
    assert not outputs[0].exists()
    app.run()
    assert b"S20" in app.session_state.workspace["report"]["csv"]


def test_presentation_keeps_pending_draft_and_hides_technical_tabs(app):
    prepare(app)
    app.toggle[0].set_value(True).run()
    assert not app.exception and not app.tabs
    assert app.session_state.workspace["state"].draft["total_cost_try"] == 6725
    button(app, "v1 taslağını onayla").click().run()
    app.toggle[0].set_value(False).run()
    assert len(app.tabs) == 4
    assert len(app.session_state.workspace["state"].requisitions) == 1


def test_quick_example_and_repricing_summary(app):
    app.button(key="demo_S20").click().run()
    assert app.session_state.identity[0] == "S20"
    button(app, "İhtiyacı hesapla ve taslak hazırla").click().run()
    button(app, "S20 fiyat değişikliğini uygula").click().run()
    button(app, "v1 taslağını onayla").click().run()
    assert any("6.725 TL → 6.950 TL" in item.value for item in app.warning)


def test_all_examples_render_in_presentation_mode(app):
    from tests.scenarios.catalog import SCENARIOS

    app.toggle[0].set_value(True).run()
    for scenario in SCENARIOS:
        app.sidebar.selectbox[0].select(scenario.id).run()
        assert not app.exception, scenario.id
        button(app, "İhtiyacı hesapla ve taslak hazırla").click().run()
        assert not app.exception, scenario.id
        assert app.session_state.workspace["state"].outcome
