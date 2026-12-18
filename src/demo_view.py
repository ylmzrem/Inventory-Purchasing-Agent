"""Read-only presentation components for the purchasing workspace."""

from datetime import date
from html import escape

import streamlit as st

from src.demo_text import PRODUCT_NAMES_TR
from src.tools.calc import compute_daily_projection


def theme():
    st.html("""<style>
    .block-container {max-width:1200px;padding-top:3.6rem;padding-bottom:3rem}
    [data-testid="stSidebar"] {border-right:1px solid #dfe8eb}
    [data-testid="stSidebarUserContent"] {padding-top:1.2rem}
    [data-testid="stForm"],[data-testid="stVerticalBlockBorderWrapper"] {border-radius:16px}
    [data-testid="stForm"] {background:white;border:1px solid #dce6ec;padding:1.2rem}
    [data-testid="stMetricValue"] {font-size:1.5rem}
    [data-testid="stAppViewContainer"] button {border-radius:10px}
    .eyebrow {font-weight:750;font-size:.78rem;color:#087766;letter-spacing:.1em;text-transform:uppercase}
    .workspace-title {font-size:clamp(1.5rem,3vw,2.25rem);font-weight:740;line-height:1.2;letter-spacing:-.035em;margin:7px 0}
    .overview {background:linear-gradient(115deg,#102d45,#114758);color:white;padding:22px 26px;border-radius:18px}
    .overview .cap {color:#ace7d6;font-size:.85rem;font-weight:650}
    .overview .headline {font-size:clamp(1.35rem,2.35vw,2rem);font-weight:700;line-height:1.25;margin:8px 0 18px}
    .data-grid {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;border-top:1px solid #ffffff38;padding-top:16px}
    .data-grid small {font-size:.87rem;color:#c9dde6;display:block}
    .data-grid strong {display:block;font-size:clamp(1.12rem,1.9vw,1.55rem);line-height:1.35;margin-top:4px}
    .offer {display:grid;grid-template-columns:1.6fr .75fr 1fr 1fr 1.1fr;gap:12px;align-items:center;
      padding:15px 18px;margin:8px 0;border-radius:12px;background:white;border:1px solid #dce6ec}
    .offer.chosen {background:#e5f6ee;border-color:#73c6a8}
    .offer small {display:block;font-size:.8rem;color:#516578}
    .offer b {font-size:1rem}
    .offer .ok {color:#087261}.offer .late {color:#9f461d}
    @media(max-width:800px){.data-grid,.offer {grid-template-columns:1fr 1fr}.overview{padding:18px}.offer>div:first-child{grid-column:1/-1}}
    </style>""")


def money(value):
    text = f"{value:,.2f}".translate(str.maketrans(",.", ".,"))
    return text.removesuffix(",00") + " TL"


def short_date(value):
    if not value:
        return "—"
    day = date.fromisoformat(value)
    return f"{day.day} {('Oca', 'Şub', 'Mar', 'Nis', 'May', 'Haz', 'Tem', 'Ağu', 'Eyl', 'Eki', 'Kas', 'Ara')[day.month - 1]}"


def unit(data, sku):
    code = next(p["unit"] for p in data["products"] if p["sku"] == sku)
    return {"pcs": "adet", "roll": "makara", "box": "kutu"}.get(code, code)


def overview(cap, title, values):
    fields = "".join(
        f"<div><small>{escape(k)}</small><strong>{escape(str(v))}</strong></div>" for k, v in values
    )
    st.html(
        f'<section class="overview"><div class="cap">{escape(cap)}</div><div class="headline">{escape(title)}</div><div class="data-grid">{fields}</div></section>'
    )


def forecast(data, sku, end):
    product = next(p for p in data["products"] if p["sku"] == sku)
    stock = next(s for s in data["stock"] if s["sku"] == sku)
    return compute_daily_projection(
        stock["physical"] - stock["allocated"],
        product["safety_stock"],
        data["as_of"],
        end,
        [d for d in data["demand"] if d["sku"] == sku],
        [o for o in data["open_orders"] if o["sku"] == sku],
    )


def chart(projection, sku):
    st.markdown(f"**Sipariş verilmezse stok seyri** · {PRODUCT_NAMES_TR[sku]}")
    values = [
        {"day": d, "stock": qty, "safety": projection["safety_stock"]} for d, qty in projection["timeline"]
    ]
    st.vega_lite_chart(
        {
            "height": 172,
            "background": "transparent",
            "data": {"values": values},
            "config": {
                "view": {"stroke": None},
                "axis": {"labelFontSize": 12, "gridColor": "#dbe6eb", "domain": False, "title": None},
            },
            "encoding": {
                "x": {
                    "field": "day",
                    "type": "temporal",
                    "axis": {"format": "%d.%m", "tickCount": 6, "grid": False},
                }
            },
            "layer": [
                {
                    "mark": {
                        "type": "line",
                        "interpolate": "step-after",
                        "strokeWidth": 3,
                        "color": "#087766",
                        "point": len(values) == 1,
                    },
                    "encoding": {
                        "y": {"field": "stock", "type": "quantitative"},
                        "tooltip": [
                            {"field": "day", "type": "temporal", "title": "Tarih", "format": "%d.%m.%Y"},
                            {"field": "stock", "type": "quantitative", "title": "Stok"},
                        ],
                    },
                },
                {
                    "mark": {"type": "rule", "color": "#c06715", "strokeDash": [6, 4], "strokeWidth": 2},
                    "encoding": {
                        "x": {"value": 0},
                        "x2": {"value": "width"},
                        "y": {"field": "safety", "aggregate": "max", "type": "quantitative"},
                    },
                },
            ],
        },
        width="stretch",
    )
    st.caption(
        f"Yeşil çizgi tahmini stoku, turuncu kesik çizgi emniyet stokunu ({projection['safety_stock']}) gösterir."
    )


def offers(state, draft):
    st.markdown("#### Tedarikçi karşılaştırması")
    rows = []
    for offer in sorted(
        state.supplier_evaluations,
        key=lambda o: (o["supplier_id"] != draft.get("supplier_id"), not o["eligible"], o["total_cost_try"]),
    ):
        chosen = offer["supplier_id"] == draft.get("supplier_id") and state.draft_status != "rejected"
        reasons = []
        if not offer["on_time"]:
            reasons.append("Geç teslim")
        if not offer["within_budget"]:
            reasons.append("Bütçe dışı")
        label = "Seçilen teklif" if chosen else " · ".join(reasons) or "Uygun"
        name = escape(offer["supplier_name"] or offer["supplier_id"])
        rows.append(f"""<div class="offer {"chosen" if chosen else ""}">
        <div><b>{name}</b><small>{escape(offer["supplier_id"])}</small></div>
        <div><small>Miktar</small><b>{offer["order_quantity"]}</b></div>
        <div><small>Teslim</small><b>{short_date(offer["delivery_date"])}</b></div>
        <div><small>Toplam</small><b>{money(offer["total_cost_try"])}</b></div>
        <div class="{"ok" if offer["eligible"] else "late"}"><b>{label}</b></div></div>""")
    st.html("".join(rows))
