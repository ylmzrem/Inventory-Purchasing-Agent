"""Turkish purchasing workspace. Run with ``streamlit run app.py``."""

from __future__ import annotations

import copy
import os
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

import streamlit as st
from dotenv import load_dotenv

from src.agent.orchestrator import create_agent
from src.agent.state import AgentState
from src.demo_text import SCENARIOS_TR, PRODUCT_NAMES_TR
from src.demo_view import theme, chart, forecast, money, offers, overview, short_date, unit
from src.tools.purchasing_tools import Toolset
from tests.eval.schema import apply_patch
from tests.run_evaluation import run
from tests.scenarios.catalog import SCENARIOS

load_dotenv(override=False)
st.set_page_config(page_title="Satın Alma Asistanı", page_icon="📦", layout="wide")
theme()

OUTCOME_LABELS = {
    "no_order": "Sipariş gerekmiyor",
    "requisition_draft": "Taslak hazır",
    "no_eligible_supplier": "Uygun tedarikçi yok",
    "clarification": "Bilgi gerekli",
    "not_found": "Ürün bulunamadı",
    None: "Planlama bekleniyor",
}
STATUS_LABELS = {"pending_approval": "Onay bekliyor", "approved": "Onaylandı", "rejected": "Reddedildi"}


def initialize(scenario, mode):
    data = copy.deepcopy(scenario.data)
    agent = create_agent(data, scenario.as_of) if mode == "LLM sohbet" else None
    state = agent.state if agent else AgentState(as_of=scenario.as_of)
    st.session_state.workspace = {
        "data": data,
        "agent": agent,
        "state": state,
        "tools": agent.tools if agent else Toolset(data, scenario.as_of, state),
        "messages": [],
        "trace": [],
        "price_changed": False,
        "notice": None,
    }


def record(name, result):
    st.session_state.workspace["trace"].append({"tool": name, "result": result})


def plan(sku, horizon, budget):
    workspace = st.session_state.workspace
    tools = workspace["tools"]
    workspace["state"].warnings = []
    result = tools.search_products(sku)
    record("search_products", result)
    inventory = tools.get_inventory_and_demand(sku)
    record("get_inventory_and_demand", inventory)
    if inventory["status"] != "ok":
        workspace["notice"] = "Ürün veya stok verisi doğrulanamadı. Araç çıktısını inceleyin."
        return
    result = tools.compare_suppliers(sku, horizon, budget_try=budget)
    record("compare_suppliers", result)
    workspace["notice"] = OUTCOME_LABELS.get(workspace["state"].outcome, result["status"])


def approve(version):
    workspace = st.session_state.workspace
    result = workspace["tools"].approve_draft(draft_version=version)
    record("approve_draft", result)
    if workspace["agent"]:
        workspace["agent"].messages.extend(
            [
                {"role": "user", "content": f"Clicked approval for v{version}."},
                {
                    "role": "assistant",
                    "content": f"UI action completed: {result['status']}. "
                    f"Current draft: {workspace['state'].to_dict()['draft']}.",
                },
            ]
        )
    if result["status"] == "data_changed_reapproval_required":
        workspace["notice"] = (
            "Veriler değişti. Güncel taslağı inceleyip yeniden onaylayın; kayıt oluşturulmadı."
        )
    elif result["status"] == "data_changed_no_draft":
        workspace["notice"] = "Veriler değişti. Onaylanabilecek taslak kalmadı. Test kaydı oluşturulmadı."
    elif result["status"] == "logged":
        workspace["notice"] = f"Test talebi kaydedildi: {result['requisition_id']}"
    else:
        workspace["notice"] = f"İşlem sonucu: {result['status']}"


def reject():
    result = st.session_state.workspace["tools"].manage_requisition("reject")
    record("manage_requisition", result)
    if st.session_state.workspace["agent"]:
        st.session_state.workspace["agent"].messages.extend(
            [
                {"role": "user", "content": "Clicked reject for the displayed draft."},
                {"role": "assistant", "content": "Draft rejected."},
            ]
        )
    st.session_state.workspace["notice"] = "Taslak reddedildi. Yeni plan oluşturarak devam edebilirsiniz."


def change_price(scenario):
    workspace = st.session_state.workspace
    workspace["previous_total"] = workspace["state"].draft["total_cost_try"]
    for turn in scenario.turns:
        for patch in turn.data_patches:
            apply_patch(workspace["data"], patch)
            record("scenario_data_patch", patch)
    workspace["price_changed"] = True
    workspace["notice"] = (
        "S20 fiyat değişikliği uygulandı. Onay sırasında canlı veriler tekrar kontrol edilecek."
    )


def select_example(sid):
    st.session_state.example = sid


configured = any(os.getenv(k) for k in ("EVREN_API_KEY", "GROQ_API_KEY", "OPENAI_API_KEY"))
with st.sidebar:
    st.markdown("### :material/inventory_2: Satın Alma Asistanı")
    presentation = st.toggle("Sunum modu", help="Teknik sekmeleri gizler. Planınız ve sohbetiniz korunur.")
    mode = st.radio(
        "Çalışma modu",
        ["Anahtarsız planlama", "LLM sohbet"] if configured else ["Anahtarsız planlama"],
        format_func=lambda m: "Form ile planla" if m == "Anahtarsız planlama" else "Yapay zekâ ile sohbet",
    )
    if not configured:
        st.caption("Canlı sohbet için sunucuda bir API anahtarı tanımlayın.")
    st.divider()
    st.markdown("**Hızlı örnekler**")
    for sid, title, icon in [
        ("S02", "Satın alma planı", "shopping_cart"),
        ("S07", "Geç teslimat", "local_shipping"),
        ("S20", "Fiyat değişikliği", "currency_exchange"),
    ]:
        st.button(
            title,
            icon=f":material/{icon}:",
            key=f"demo_{sid}",
            on_click=select_example,
            args=(sid,),
            width="stretch",
        )
    scenario_id = st.selectbox(
        "Örnek veri seti",
        [s.id for s in SCENARIOS],
        index=1,
        key="example",
        format_func=lambda sid: f"{sid} · {SCENARIOS_TR[sid][0]}",
    )
    scenario = next(s for s in SCENARIOS if s.id == scenario_id)
    st.caption("Örnek veya mod değişince oturum temizlenir. Gerçek sipariş oluşturulmaz.")
    reset = st.button("Oturumu sıfırla", icon=":material/restart_alt:", width="stretch")
identity = (scenario.id, mode)
if st.session_state.get("identity") != identity or reset:
    try:
        initialize(scenario, mode)
        st.session_state.identity = identity
        st.session_state.revision = st.session_state.get("revision", 0) + 1
    except Exception:
        st.error("Çalışma alanı başlatılamadı. Sağlayıcı ayarlarını kontrol edin.")
        st.stop()
workspace = st.session_state.workspace
state = workspace["state"]
data = workspace["data"]
snapshot = state.to_dict()
draft = snapshot["draft"]
title, example = SCENARIOS_TR[scenario.id]
status = STATUS_LABELS.get(state.draft_status, OUTCOME_LABELS.get(state.outcome, "Planlama bekleniyor"))
st.html(
    f'<div class="eyebrow">TEST ORTAMI &nbsp; / &nbsp; {scenario.id} &nbsp; · &nbsp; 1 ARALIK 2026</div><div class="workspace-title">{title}</div>'
)
if presentation:
    planning_tab = st.container()
else:
    planning_tab, data_tab, trace_tab, eval_tab = st.tabs(
        ["Planlama ve onay", "Kaynak veriler", "İşlem adımları", "Değerlendirme"]
    )

with planning_tab:
    request = scenario.request or {}
    products = [p["sku"] for p in data["products"]]
    if mode == "Anahtarsız planlama":
        if not scenario.request:
            st.info(
                "Bu örnekte eksik bilgi var. Soruyu asistanla denemek için sohbeti seçin veya aşağıdan ürün ve tarih girin."
            )
        form_area = st.expander("Planı düzenle", expanded=False) if draft else st.container()
        with form_area, st.form(f"planning_{st.session_state.revision}"):
            columns = st.columns([1.55, 1, 1])
            sku = columns[0].selectbox(
                "Ürün / SKU",
                products,
                format_func=lambda k: PRODUCT_NAMES_TR[k],
                index=products.index(request["sku"]) if request.get("sku") in products else 0,
            )
            horizon = columns[1].date_input(
                "Planlama son tarihi",
                value=date.fromisoformat(request.get("horizon_end", "2026-12-29")),
                min_value=date.fromisoformat(scenario.as_of),
                format="DD.MM.YYYY",
            )
            budget = columns[2].number_input(
                "Bütçe (TL)",
                min_value=0.0,
                value=float(request.get("budget_try") or 0),
                step=100.0,
                help="Sıfır girildiğinde bütçe sınırı uygulanmaz.",
            )
            submitted = st.form_submit_button(
                "İhtiyacı hesapla ve taslak hazırla",
                icon=":material/arrow_forward:",
                type="primary",
                width="stretch",
            )
        if submitted:
            try:
                plan(sku, horizon.isoformat(), budget or None)
                st.rerun()
            except (ValueError, KeyError, TypeError):
                st.error("Hesaplama tamamlanamadı. Ürün, tarih ve kaynak verileri kontrol edin.")
        if not draft:
            projection = forecast(data, sku, horizon)
            u = unit(data, sku)
            overview(
                f"{sku}  ·  {short_date(horizon.isoformat())} tarihine kadar",
                PRODUCT_NAMES_TR[sku],
                [
                    ("Kullanılabilir stok", f"{projection['available_stock']} {u}"),
                    ("Emniyet stoku", f"{projection['safety_stock']} {u}"),
                    ("Net ihtiyaç", f"{projection['net_requirement']} {u}"),
                    ("İlk ihtiyaç", short_date(projection["need_date"])),
                ],
            )
            chart(projection, sku)
    else:
        history = workspace["messages"]
        if history:
            chat = st.expander("Sohbeti göster", expanded=False) if draft else st.container()
            with chat:
                for message in history:
                    with st.chat_message(message["role"]):
                        st.write(message["content"])
        else:
            with st.container(border=True):
                st.caption("Örnek istek · Gönderim model kredisi kullanır")
                st.markdown(f"#### {example}")
                send_example = st.button("Örneği asistana gönder", type="primary", icon=":material/send:")
        prompt = st.chat_input("Ürün, tarih veya takip sorunuzu yazın")
        if not history and send_example:
            prompt = example
        if prompt:
            workspace["notice"] = None
            history.append({"role": "user", "content": prompt})
            try:
                with st.spinner("Asistan stok ve tedarikçi verilerini inceliyor…"):
                    response = workspace["agent"].send(prompt)
                history.append({"role": "assistant", "content": response})
                st.rerun()
            except Exception:
                st.error(
                    "Sağlayıcı isteği tamamlanamadı. Bağlantıyı ve API yapılandırmasını kontrol edip tekrar deneyin."
                )
    if workspace["notice"] and workspace["notice"] != OUTCOME_LABELS.get(state.outcome):
        (st.success if state.draft_status == "approved" else st.info)(workspace["notice"])
    if "stale_data" in state.warnings:
        st.warning("Stok verisi 24 saatten eski. Karar vermeden önce güncelliğini kontrol edin.")
    if draft:
        sku = draft["sku"]
        u = unit(data, sku)
        if draft.get("supplier_id"):
            supplier = next(o for o in data["suppliers"] if o["supplier_id"] == draft["supplier_id"])
            overview(
                f"{status}  ·  v{state.draft_version}  ·  {sku}",
                f"{supplier['name']}  ·  {money(draft['total_cost_try'])}",
                [
                    ("Net ihtiyaç", f"{draft['net_requirement']} {u}"),
                    ("Sipariş", f"{draft['order_quantity']} {u}"),
                    ("Teslim", short_date(draft["delivery_date"])),
                    ("İhtiyaç tarihi", short_date(draft["need_date"])),
                ],
            )
        else:
            overview(
                PRODUCT_NAMES_TR[sku],
                status,
                [
                    ("Kullanılabilir stok", f"{draft['available_stock']} {u}"),
                    ("Net ihtiyaç", f"{draft['net_requirement']} {u}"),
                    ("İlk ihtiyaç", short_date(draft["need_date"])),
                    ("Test kaydı", len(state.requisitions)),
                ],
            )
        if state.awaiting_reapproval:
            old = workspace.get("previous_total")
            change = f"{money(old)} → {money(draft['total_cost_try'])}. " if old is not None else ""
            st.warning(change + "Önceki onay geçersiz. Güncel tutarı kontrol edip yeniden onaylayın.")
        if state.draft_status == "pending_approval":
            version = state.draft_version
            buttons = st.columns(3 if scenario.id == "S20" else 2)
            buttons[0].button(
                f"v{version} taslağını onayla",
                key=f"approve_{version}",
                on_click=approve,
                args=(version,),
                icon=":material/check_circle:",
                type="primary",
                width="stretch",
            )
            buttons[1].button(
                "Taslağı reddet",
                key=f"reject_{version}",
                on_click=reject,
                icon=":material/close:",
                width="stretch",
            )
            if scenario.id == "S20":
                buttons[2].button(
                    "S20 fiyat değişikliğini uygula",
                    on_click=change_price,
                    args=(scenario,),
                    disabled=workspace["price_changed"],
                    width="stretch",
                )
        if state.supplier_evaluations:
            offers(state, draft)
        if state.current_horizon_end:
            with st.expander("Stok ihtiyacı nasıl oluştu?"):
                chart(forecast(data, sku, state.current_horizon_end), sku)
    if state.requisitions:
        with st.expander(f"Kaydedilen test talepleri · {len(state.requisitions)}"):
            st.dataframe(snapshot["requisitions"], hide_index=True, width="stretch")
if presentation:
    st.stop()

with data_tab:
    st.caption(
        "Hesaplama sırasında okunan güncel oturum verileri. Veri seti değişimi ve sıfırlama oturumu yeniden başlatır."
    )
    for table, title in [
        ("products", "Ürünler"),
        ("stock", "Stok"),
        ("demand", "Talep"),
        ("open_orders", "Açık siparişler"),
        ("suppliers", "Tedarikçiler"),
    ]:
        with st.expander(title, expanded=table == "stock"):
            st.dataframe(workspace["data"][table], hide_index=True, width="stretch")
    st.write("Kur (1 birim → TL)", workspace["data"]["fx_rates"])
with trace_tab:
    st.subheader("İşlem özeti")
    usage = state.to_dict()["usage"]
    if usage["by_model"]:
        st.caption("Model · " + ", ".join(usage["by_model"]))
        costs = st.columns(3)
        costs[0].metric("Girdi tokenı", usage["input_tokens"])
        costs[1].metric("Çıktı tokenı", usage["output_tokens"])
        if usage["credits_cr"] is not None:
            costs[2].metric("Evren kredisi", f"{usage['credits_cr']:.4f} CR")
        else:
            costs[2].metric(
                "Tahmini maliyet", "—" if usage["cost_usd"] is None else f"${usage['cost_usd']:.6f}"
            )
    names = {
        "search_products": "Ürün arandı",
        "get_inventory_and_demand": "Stok ve talep okundu",
        "calculate_net_requirements": "Net ihtiyaç hesaplandı",
        "compare_suppliers": "Tedarikçi teklifleri incelendi",
        "manage_requisition": "Talep işlendi",
        "record_clarification": "Eksik bilgi soruldu",
    }
    for i, name in enumerate(state.tool_calls, 1):
        st.write(f"{i}. {names.get(name, name)}")
    with st.expander("Teknik durum ve kayıtlar"):
        st.json(state.to_dict())
    if mode == "LLM sohbet":
        with st.expander("Model ve araç mesajları"):
            st.json(workspace["agent"].messages)
    for index, entry in enumerate(workspace["trace"], 1):
        with st.expander(f"{index}. {entry['tool']}"):
            st.json(entry["result"])
    if not workspace["trace"] and mode != "LLM sohbet":
        st.caption("Plan oluşturduğunuzda gerçek araç çıktıları burada görünür.")

with eval_tab:
    st.subheader("Senaryo kontrolü")
    st.write(example)
    with st.expander("Örnek konuşma ve beklenen hesap"):
        for turn in scenario.turns:
            st.write(turn.user)
        st.json(scenario.expected.calc)
        for step in scenario.derivation:
            st.write("•", step)
    st.caption("Testler ayrı verilerle çalışır. Mevcut taslak ve kayıtlarınız değişmez.")
    offline = st.button("Çevrimdışı testleri çalıştır")
    live = False
    if configured:
        st.caption("Canlı test, seçili senaryonun tüm mesajlarını sağlayıcıya gönderir ve kredi kullanır.")
        live = st.button(f"{scenario.id} senaryosunu canlı test et")
    if live or offline:
        systems = ["agent"] if live else ["scripted", "baseline"]
        workspace.pop("report", None)
        try:
            with (
                st.spinner("Senaryolar kontrol ediliyor…"),
                TemporaryDirectory(prefix="inventory-") as folder,
            ):
                report = run(systems, [scenario.id] if live else None, out_root=Path(folder))
                report["csv"] = report.pop("paths")["csv"].read_bytes()
                workspace["report"] = report
        except OSError:
            st.error("Test raporu oluşturulamadı. Lütfen yeniden deneyin.")
    if "report" in workspace:
        report = workspace["report"]
        for system, scores in report["scores"].items():
            label = {
                "agent": "Canlı model",
                "scripted": "Önceden belirlenmiş araç çağrıları",
                "baseline": "Kural tabanlı hesap",
            }[system]
            passed = sum(s.task_success for s in scores)
            st.progress(
                passed / len(scores) if scores else 0, text=f"{label} · {passed} / {len(scores)} başarılı"
            )
            failed = [s.scenario_id for s in scores if not s.task_success]
            if failed:
                st.warning("Kontrol gereken senaryolar · " + ", ".join(failed))
        for system in report["skipped"]:
            st.warning(f"{system} çalıştırılamadı. Yapılandırmayı kontrol edin.")
        st.download_button("Sonuçları indir", report["csv"], file_name="scores.csv", mime="text/csv")
