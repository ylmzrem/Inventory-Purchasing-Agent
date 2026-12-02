from concurrent.futures import ThreadPoolExecutor
import pytest
from data.seed_data import seed_database
from src.db.database import init_db, get_connection, load_scenario_data
from src.tools.erp_tools import (
    stok_sorgula,
    satin_alma_taslagi_olustur,
    satin_alma_talebi_kaydet,
    compute_approval_token,
    _compute_data_hash,
)
from src.tools.schemas import ERP_TOOLS_MAP, ERP_TOOL_SCHEMAS
from tests.scenarios.catalog import SCENARIOS


@pytest.fixture
def test_db(tmp_path):
    db_file = tmp_path / "test_erp.db"
    seed_database(db_file)
    return db_file


def test_kayit_araci_model_semasinda_olmamali():
    schema_names = [t["function"]["name"] for t in ERP_TOOL_SCHEMAS]
    assert "satin_alma_talebi_kaydet" not in schema_names
    assert "satin_alma_talebi_kaydet" not in ERP_TOOLS_MAP


def test_katalog_senaryolari_yukleme_ve_dogrulama(tmp_path):
    for sc in SCENARIOS:
        db_file = tmp_path / f"{sc.id}.db"
        conn = init_db(db_file)
        load_scenario_data(conn, sc.data)
        conn.close()

    s01 = SCENARIOS[0]
    db_s01 = tmp_path / f"{s01.id}.db"
    first_sku = s01.data["products"][0]["sku"]
    stok = stok_sorgula(first_sku, db_path=db_s01)
    assert stok["sku"] == first_sku
    assert stok["available_stock"] == stok["physical_stock"] - stok["allocated_stock"]


def test_gecersiz_stokla_taslak_durmali(test_db):
    conn = get_connection(test_db)
    conn.execute("UPDATE inventory SET allocated_stock = 999 WHERE sku = 'PRD-001'")
    conn.commit()
    conn.close()

    draft = satin_alma_taslagi_olustur(
        sku="PRD-001", start_date="2026-11-23", end_date="2026-12-07",
        rationale="Test", db_path=test_db
    )
    assert draft["error"] == "INVALID_INVENTORY_RECORD"


def test_taslak_hesabi_ve_hmac_onay_guvenligi(test_db):
    # PRD-002 için miktar ve maliyeti araç kendisi hesaplamalı
    draft = satin_alma_taslagi_olustur(
        sku="PRD-002", start_date="2026-11-23", end_date="2026-12-07",
        rationale="Zamanında teslimat.", db_path=test_db
    )
    assert draft["status"] == "DRAFT"
    assert "snapshot_hash" not in draft  # Model hash'i görmemeli
    assert draft["quantity"] == 225  # 150 + 120 + 100(safety) - 100(avail) - 50(PO) = 220 -> 25'in katı: 225
    assert draft["supplier_id"] == "SUP-01"

    req_id = draft["req_id"]
    # Sahte/tahmin edilen token reddedilmeli
    bad_auth = satin_alma_talebi_kaydet(req_id, approval_token="fake-token", db_path=test_db)
    assert bad_auth["error"] == "INVALID_APPROVAL_TOKEN"

    # Uygulama katmanı veritabanındaki hash ile HMAC token üretir
    snap_hash = _compute_data_hash("PRD-002", "2026-11-23", "2026-12-07", db_path=test_db)
    valid_token = compute_approval_token(req_id, snap_hash)

    # Onay öncesi kur değişirse DATA_CHANGED vermeli
    conn = get_connection(test_db)
    conn.execute("UPDATE fx_rates SET rate_to_try = 40.0 WHERE currency = 'USD'")
    conn.commit()
    conn.close()

    changed = satin_alma_talebi_kaydet(req_id, approval_token=valid_token, db_path=test_db)
    assert changed["error"] == "DATA_CHANGED"


def test_eszamanli_idempotency_ve_kayit(test_db):
    def _create():
        return satin_alma_taslagi_olustur(
            sku="PRD-002", start_date="2026-11-23", end_date="2026-12-07",
            rationale="Eşzamanlı taslak", idempotency_key="IDEMP-001", db_path=test_db
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        drafts = list(pool.map(lambda _: _create(), range(2)))

    assert drafts[0]["req_id"] == drafts[1]["req_id"]

    req_id = drafts[0]["req_id"]
    snap_hash = _compute_data_hash("PRD-002", "2026-11-23", "2026-12-07", db_path=test_db)
    token = compute_approval_token(req_id, snap_hash)

    def _save():
        return satin_alma_talebi_kaydet(req_id, approval_token=token, db_path=test_db)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: _save(), range(2)))

    succeeded = [r for r in results if "error" not in r and r.get("status") == "SAVED"]
    rejected = [r for r in results if r.get("error") in ("DUPLICATE_EXECUTION", "CONCURRENT_CONFLICT")]
    assert len(succeeded) == 1
    assert len(rejected) == 1