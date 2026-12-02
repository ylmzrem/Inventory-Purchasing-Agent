import os
import hmac
import uuid
import json
import hashlib
import sqlite3
from datetime import datetime
from src.db.database import get_connection, DEFAULT_DB_PATH
from src.tools.calc import compute_daily_projection, evaluate_suppliers

# Yalnızca uygulama katmanının bildiği gizli onay anahtarı
_DEFAULT_APPROVAL_SECRET = os.getenv("APPROVAL_HMAC_SECRET", "app-internal-secret-key-2026")


def kurlari_getir(db_path=DEFAULT_DB_PATH) -> dict[str, float]:
    """Veritabanındaki güncel döviz kurlarını (para birimi -> TRY) döndürür."""
    conn = get_connection(db_path)
    rows = conn.execute("SELECT currency, rate_to_try FROM fx_rates").fetchall()
    conn.close()
    return {r["currency"]: float(r["rate_to_try"]) for r in rows}


def stok_sorgula(sku: str, db_path=DEFAULT_DB_PATH) -> dict:
    """Ürünün fiziksel, bloke ve kullanılabilir stok miktarını zaman damgasıyla getirir."""
    conn = get_connection(db_path)
    row = conn.execute("""
        SELECT p.sku, p.sku AS product_id, p.name, p.unit, p.pcs_per_unit,
               p.safety_stock, p.reorder_point, p.min_order_qty, p.pack_multiple,
               i.physical_stock, i.allocated_stock, i.updated_at
        FROM products p
        JOIN inventory i ON p.sku = i.sku
        WHERE p.sku = ?
    """, (sku,)).fetchone()
    conn.close()

    if not row:
        return {"error": "UNKNOWN_PRODUCT", "message": f"Bilinmeyen ürün kodu: {sku}"}

    data = dict(row)
    if data["physical_stock"] < 0 or data["allocated_stock"] < 0 or data["allocated_stock"] > data["physical_stock"]:
        return {
            "error": "INVALID_INVENTORY_RECORD",
            "message": "Stok kaydı hatalı veya tutarsız. İşlem durduruldu.",
            "raw": data
        }

    data["available_stock"] = data["physical_stock"] - data["allocated_stock"]
    return data


def talep_getir(sku: str, start_date: str, end_date: str, db_path=DEFAULT_DB_PATH) -> dict:
    """Belirtilen tarih aralığındaki tarihli talepleri getirir."""
    conn = get_connection(db_path)
    rows = conn.execute("""
        SELECT demand_id, demand_date, quantity, is_covered_by_allocation
        FROM demand_forecast
        WHERE sku = ? AND demand_date BETWEEN ? AND ?
        ORDER BY demand_date ASC
    """, (sku, start_date, end_date)).fetchall()
    conn.close()

    schedule = [dict(r) for r in rows]
    uncovered_total = sum(r["quantity"] for r in schedule if not r["is_covered_by_allocation"])
    return {
        "sku": sku,
        "start_date": start_date,
        "end_date": end_date,
        "total_uncovered_demand": uncovered_total,
        "schedule": schedule
    }


def acik_siparisler(sku: str, db_path=DEFAULT_DB_PATH) -> dict:
    """Ürüne ait kesinleşmiş veya yoldaki açık siparişleri döndürür."""
    conn = get_connection(db_path)
    rows = conn.execute("""
        SELECT po_id, quantity, expected_date, status
        FROM open_orders
        WHERE sku = ? AND status IN ('CONFIRMED', 'IN_TRANSIT', 'DELAYED')
        ORDER BY expected_date ASC
    """, (sku,)).fetchall()
    conn.close()
    return {"sku": sku, "open_orders": [dict(r) for r in rows]}


def tedarikci_listesi(sku: str, db_path=DEFAULT_DB_PATH) -> dict:
    """Ürünü temin edebilen tedarikçileri, teslim sürelerini ve kademeli fiyatlarını getirir."""
    conn = get_connection(db_path)
    suppliers = conn.execute("""
        SELECT sp.id AS sp_id, s.supplier_id, s.name, s.reliability_score, s.notes,
               sp.sku, sp.lead_time_days, sp.lead_time_type, sp.min_order_qty, sp.pack_multiple,
               sp.freight_fixed, sp.freight_per_unit, sp.currency
        FROM supplier_products sp
        JOIN suppliers s ON sp.supplier_id = s.supplier_id
        WHERE sp.sku = ?
    """, (sku,)).fetchall()

    result = []
    for sup in suppliers:
        sup_dict = dict(sup)
        tiers = conn.execute("""
            SELECT min_qty, max_qty, unit_price
            FROM price_tiers
            WHERE supplier_product_id = ?
            ORDER BY min_qty ASC
        """, (sup_dict["sp_id"],)).fetchall()
        sup_dict["price_tiers"] = [dict(t) for t in tiers]
        del sup_dict["sp_id"]
        result.append(sup_dict)

    conn.close()
    return {"sku": sku, "suppliers": result}


def _compute_data_hash(sku: str, start_date: str, end_date: str, db_path=DEFAULT_DB_PATH) -> str:
    """Stok, talep, açık sipariş, tedarikçi ve döviz kurlarının tam özet hash'ini üretir."""
    snapshot = {
        "stock": stok_sorgula(sku, db_path=db_path),
        "demand": talep_getir(sku, start_date, end_date, db_path=db_path),
        "orders": acik_siparisler(sku, db_path=db_path),
        "suppliers": tedarikci_listesi(sku, db_path=db_path),
        "fx_rates": kurlari_getir(db_path=db_path),
    }
    return hashlib.sha256(json.dumps(snapshot, sort_keys=True).encode("utf-8")).hexdigest()


def compute_approval_token(req_id: str, snapshot_hash: str, secret_key: str = _DEFAULT_APPROVAL_SECRET) -> str:
    """Uygulama katmanının gizli anahtarla ürettiği HMAC-SHA256 kullanıcı onay imzası."""
    msg = f"APPROVED:{req_id}:{snapshot_hash}".encode("utf-8")
    return hmac.new(secret_key.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def satin_alma_taslagi_olustur(
    sku: str,
    start_date: str,
    end_date: str,
    supplier_id: str | None = None,
    budget_try: float | None = None,
    rationale: str = "",
    idempotency_key: str | None = None,
    db_path=DEFAULT_DB_PATH
) -> dict:
    """
    Sayısal değerleri modelden almaz; calc.py motorunu kullanarak net ihtiyacı,
    miktarı, maliyeti ve teslim tarihlerini kendisi hesaplar ve DRAFT kaydı açar.
    """
    stock_data = stok_sorgula(sku, db_path=db_path)
    if "error" in stock_data:
        return {
            "error": stock_data["error"],
            "message": f"Stok doğrulaması başarısız olduğu için taslak oluşturulamadı: {stock_data.get('message')}"
        }

    demand_data = talep_getir(sku, start_date, end_date, db_path=db_path)
    orders_data = acik_siparisler(sku, db_path=db_path)
    suppliers_data = tedarikci_listesi(sku, db_path=db_path)
    fx_rates = kurlari_getir(db_path=db_path)

    proj = compute_daily_projection(
        available_stock=stock_data["available_stock"],
        safety_stock=stock_data["safety_stock"],
        as_of=start_date,
        horizon_end=end_date,
        demand_items=demand_data["schedule"],
        open_orders=orders_data["open_orders"],
    )

    if proj["need_date"] is None or proj["net_requirement"] <= 0:
        return {
            "error": "NO_PURCHASE_NEEDED",
            "message": "Mevcut stok ve zamanında gelecek siparişler dönemsel ihtiyacı karşılıyor.",
            "calc": proj
        }

    try:
        evaluations = evaluate_suppliers(
            sku=sku,
            net_requirement=proj["net_requirement"],
            need_date=proj["need_date"],
            as_of=start_date,
            suppliers=suppliers_data["suppliers"],
            fx_rates=fx_rates,
            budget_try=budget_try,
        )
    except ValueError as exc:
        return {"error": "FX_RATE_ERROR", "message": str(exc)}

    candidates = [e for e in evaluations if e["eligible"]]
    if supplier_id:
        candidates = [e for e in candidates if e["supplier_id"] == supplier_id]

    if not candidates:
        return {
            "error": "NO_ELIGIBLE_SUPPLIER",
            "message": "Teslim tarihi veya bütçe koşullarını sağlayan uygun tedarikçi bulunamadı.",
            "evaluations": evaluations
        }

    best = min(candidates, key=lambda e: (e["total_cost_try"], e["delivery_date"], e["supplier_id"]))
    req_id = f"REQ-{uuid.uuid4().hex[:8].upper()}"
    snap_hash = _compute_data_hash(sku, start_date, end_date, db_path=db_path)
    now = datetime.now().isoformat()

    conn = get_connection(db_path)
    try:
        conn.isolation_level = None
        conn.execute("BEGIN IMMEDIATE")

        if idempotency_key:
            existing = conn.execute(
                "SELECT * FROM purchase_requisitions WHERE idempotency_key = ?",
                (idempotency_key,)
            ).fetchone()
            if existing:
                conn.execute("COMMIT")
                ex = dict(existing)
                ex["duplicate"] = True
                return ex

        conn.execute("""
            INSERT INTO purchase_requisitions
            (req_id, idempotency_key, sku, supplier_id, quantity, total_cost, currency,
             start_date, end_date, required_date, expected_delivery_date, rationale, status, data_snapshot_hash, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'DRAFT', ?, ?)
        """, (
            req_id, idempotency_key, sku, best["supplier_id"], best["order_quantity"],
            best["total_cost_try"], "TRY", start_date, end_date, proj["need_date"],
            best["delivery_date"], rationale, snap_hash, now
        ))
        conn.execute("COMMIT")
    except sqlite3.IntegrityError:
        conn.execute("ROLLBACK")
        if idempotency_key:
            existing = conn.execute(
                "SELECT * FROM purchase_requisitions WHERE idempotency_key = ?",
                (idempotency_key,)
            ).fetchone()
            if existing:
                ex = dict(existing)
                ex["duplicate"] = True
                return ex
        return {"error": "INTEGRITY_ERROR", "message": "Mükerrer taslak kaydı engellendi."}
    finally:
        conn.close()

    return {
        "req_id": req_id,
        "sku": sku,
        "supplier_id": best["supplier_id"],
        "quantity": best["order_quantity"],
        "total_cost_try": best["total_cost_try"],
        "currency": "TRY",
        "start_date": start_date,
        "end_date": end_date,
        "required_date": proj["need_date"],
        "expected_delivery_date": best["delivery_date"],
        "rationale": rationale,
        "status": "DRAFT"
    }


def satin_alma_talebi_kaydet(
    req_id: str,
    approval_token: str | None = None,
    secret_key: str = _DEFAULT_APPROVAL_SECRET,
    db_path=DEFAULT_DB_PATH
) -> dict:
    """
    LLM araç listesinde yer almaz; yalnızca uygulama katmanından geçerli HMAC onay imzası
    sağlandığında ve temel veriler değişmemişse talebi SAVED olarak kaydeder.
    """
    if not approval_token:
        return {
            "error": "APPROVAL_REQUIRED",
            "message": "Uygulama katmanından doğrulanmış kullanıcı onay imzası olmadan kayıt yapılamaz."
        }

    conn = get_connection(db_path)
    try:
        conn.isolation_level = None
        conn.execute("BEGIN IMMEDIATE")

        row = conn.execute("SELECT * FROM purchase_requisitions WHERE req_id = ?", (req_id,)).fetchone()
        if not row:
            conn.execute("ROLLBACK")
            return {"error": "NOT_FOUND", "message": f"Taslak bulunamadı: {req_id}"}

        req = dict(row)
        expected_token = compute_approval_token(req_id, req["data_snapshot_hash"], secret_key=secret_key)
        if not hmac.compare_digest(approval_token, expected_token):
            conn.execute("ROLLBACK")
            return {
                "error": "INVALID_APPROVAL_TOKEN",
                "message": "Geçersiz veya yetkisiz onay imzası."
            }

        if req["status"] == "SAVED":
            conn.execute("ROLLBACK")
            return {
                "error": "DUPLICATE_EXECUTION",
                "message": "Mükerrer işlem engellendi: Bu talep zaten kaydedilmiş.",
                "req_id": req_id,
                "status": "SAVED"
            }

        current_hash = _compute_data_hash(req["sku"], req["start_date"], req["end_date"], db_path=db_path)
        if current_hash != req["data_snapshot_hash"]:
            conn.execute("ROLLBACK")
            return {
                "error": "DATA_CHANGED",
                "message": "Taslak oluşturulduktan sonra stok, talep, sipariş, tedarikçi veya kur verisi değişti. Yeniden hesaplama ve onay gerekli."
            }

        cursor = conn.execute(
            "UPDATE purchase_requisitions SET status = 'SAVED' WHERE req_id = ? AND status = 'DRAFT'",
            (req_id,)
        )
        if cursor.rowcount == 0:
            conn.execute("ROLLBACK")
            return {
                "error": "CONCURRENT_CONFLICT",
                "message": "Eşzamanlı işlem tespit edildi; kayıt yalnızca bir kez işlendi."
            }

        conn.execute("COMMIT")
        return {
            "req_id": req_id,
            "status": "SAVED",
            "message": "Satın alma talebi test ortamına kaydedildi. Fiziksel stok artırılmadı."
        }
    except sqlite3.Error as exc:
        conn.execute("ROLLBACK")
        return {"error": "DB_ERROR", "message": str(exc)}
    finally:
        conn.close()