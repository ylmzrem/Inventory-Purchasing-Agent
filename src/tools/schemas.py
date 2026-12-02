from src.tools.erp_tools import (
    stok_sorgula,
    talep_getir,
    acik_siparisler,
    tedarikci_listesi,
    kurlari_getir,
    satin_alma_taslagi_olustur,
)

# Modelin doğrudan çağırabileceği araçlar (kayıt aracı burada yer almaz)
ERP_TOOLS_MAP = {
    "stok_sorgula": stok_sorgula,
    "talep_getir": talep_getir,
    "acik_siparisler": acik_siparisler,
    "tedarikci_listesi": tedarikci_listesi,
    "kurlari_getir": kurlari_getir,
    "satin_alma_taslagi_olustur": satin_alma_taslagi_olustur,
}

ERP_TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "stok_sorgula",
            "description": "Bir ürünün fiziksel stok, ayrılmış/bloke stok, kullanılabilir stok, emniyet stoku ve sipariş kurallarını zaman damgasıyla getirir.",
            "parameters": {
                "type": "object",
                "properties": {
                    "sku": {"type": "string", "description": "Ürün kodu (SKU), örn: PRD-001"}
                },
                "required": ["sku"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "talep_getir",
            "description": "Belirli bir ürün için başlangıç ve bitiş tarihleri arasındaki tarihli talepleri getirir.",
            "parameters": {
                "type": "object",
                "properties": {
                    "sku": {"type": "string"},
                    "start_date": {"type": "string", "description": "YYYY-MM-DD"},
                    "end_date": {"type": "string", "description": "YYYY-MM-DD"}
                },
                "required": ["sku", "start_date", "end_date"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "acik_siparisler",
            "description": "Ürüne ait verilmiş ve depoya gelmesi beklenen açık satın alma siparişlerini listeler.",
            "parameters": {
                "type": "object",
                "properties": {"sku": {"type": "string"}},
                "required": ["sku"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "tedarikci_listesi",
            "description": "Ürünü sağlayabilen tedarikçileri, teslim sürelerini, nakliye ücretlerini ve kademeli birim fiyatlarını getirir.",
            "parameters": {
                "type": "object",
                "properties": {"sku": {"type": "string"}},
                "required": ["sku"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "kurlari_getir",
            "description": "Veritabanındaki güncel döviz kurlarını (TRY karşılıklarını) getirir.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "satin_alma_taslagi_olustur",
            "description": "Hesaplama motorunu kullanarak miktar, maliyet ve teslim tarihlerini otomatik hesaplar ve kullanıcı onayına sunulmak üzere DRAFT satın alma talebi oluşturur.",
            "parameters": {
                "type": "object",
                "properties": {
                    "sku": {"type": "string"},
                    "start_date": {"type": "string", "description": "YYYY-MM-DD"},
                    "end_date": {"type": "string", "description": "YYYY-MM-DD"},
                    "supplier_id": {"type": "string", "description": "İsteğe bağlı tercih edilen tedarikçi kodu"},
                    "budget_try": {"type": "number", "description": "İsteğe bağlı TRY bütçe üst sınırı"},
                    "rationale": {"type": "string", "description": "Seçim gerekçesi açıklaması"}
                },
                "required": ["sku", "start_date", "end_date", "rationale"]
            }
        }
    }
]