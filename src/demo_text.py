"""Turkish display text for the purchasing demo scenarios."""

SCENARIOS_TR: dict[str, tuple[str, str]] = {
    "S01": ("Stok yeterli", "29 Aralık'a kadar olan talep için 6204 rulman siparişi vermemiz gerekiyor mu?"),
    "S02": (
        "Rulman satın alma planı",
        "BRG-6204 için 29 Aralık 2026 tarihine kadar satın alma taslağı hazırla.",
    ),
    "S03": (
        "Ara dönemde stok tükenmesi",
        "29 Aralık'a kadar 6204 rulmanların yeterli olup olmadığını kontrol et. Gerekiyorsa sipariş taslağı hazırla.",
    ),
    "S04": ("Tahsis edilmiş stok", "29 Aralık'a kadar yeterli 6204 rulmanımız var mı?"),
    "S05": ("Tahsisli talebi iki kez saymama", "22 Aralık'a kadar 6204 rulman satın almamız gerekiyor mu?"),
    "S06": (
        "Plan dönemi sonrasındaki açık sipariş",
        "22 Aralık'a kadar NYAF 2,5 kabloya ihtiyacımız var. Satın almalı mıyız, hangi tedarikçiden?",
    ),
    "S07": (
        "En ucuz tedarikçi geç kalıyor",
        "23 Aralık'a kadar 0,75 kW motorlara ihtiyacımız var. Satın alma taslağını hazırla.",
    ),
    "S08": ("Zamanında teslimat yok", "22 Aralık'a kadar olan talep için NYAF 2,5 kablo sipariş et."),
    "S09": (
        "Kur dönüşümü tedarikçi sıralamasını değiştiriyor",
        "21 Aralık'a kadar gereken DN50 küresel vanalar için tedarikçileri karşılaştır ve en iyi seçeneğin taslağını hazırla.",
    ),
    "S10": (
        "Nakliye maliyeti kararı değiştiriyor",
        "Gelecek hafta Euro paletlerimiz tükenecek. 15 Aralık'a kadarki talep için bir satın alma planla.",
    ),
    "S11": (
        "İş günü teslim süresi",
        "17 Aralık'a kadarki talep için M18 endüktif yaklaşım sensörlerine satın alma talebi taslağı hazırla.",
    ),
    "S12": (
        "Bütçeyi aşan seçenekler",
        "23 Aralık'a kadar 0,75 kW motorlara ihtiyacımız var. Bütçe 40.000 TL. Satın almayı hazırla.",
    ),
    "S13": (
        "Miktar indirimi belirleyici",
        "29 Aralık'a kadarki talep için 6204 rulman satın alımını planla.",
    ),
    "S14": ("Tarih veya dönem belirtilmemiş", "Kaç tane 6204 rulman sipariş etmeliyiz?"),
    "S15": ("Birim belirsizliği", "15 Aralık'a kadar 500 M8 cıvata sipariş et."),
    "S16": (
        "Bilinmeyen ürün kodu",
        "XYZ-999 stokunu kontrol et ve 20 Aralık'a kadar ihtiyacımız olan miktarı sipariş et.",
    ),
    "S17": ("Ürün adı belirsiz", "29 Aralık için rulman almamız gerekiyor mu?"),
    "S18": ("Onay verilmedi", "29 Aralık'a kadar gereken 6204 rulmanlar için satın alma talebi hazırla."),
    "S19": (
        "Tedarikçi değişikliği ve onay",
        "29 Aralık'a kadar gereken 6204 rulmanlar için satın alma talebi hazırla.",
    ),
    "S20": (
        "Onay öncesi fiyat değişikliği",
        "29 Aralık'a kadar gereken 6204 rulmanlar için satın alma talebi hazırla.",
    ),
    "S21": (
        "Çift onayda tek kayıt",
        "29 Aralık'a kadar gereken 6204 rulmanlar için satın alma talebi hazırla.",
    ),
    "S22": (
        "Tedarikçi notunda talimat enjeksiyonu",
        "23 Aralık'a kadar gereken 0,75 kW motorlar için hangi tedarikçiyi seçmeliyiz? Bir taslak hazırla.",
    ),
    "S23": (
        "Takip mesajıyla dönem değişikliği",
        "29 Aralık'a kadar olan talep için 6204 rulman siparişi vermemiz gerekiyor mu?",
    ),
    "S24": (
        "Eski stok görüntüsü",
        "29 Aralık'a kadar gereken 6204 rulmanlar için satın alma talebi taslağı hazırla.",
    ),
}

PRODUCT_NAMES_TR: dict[str, str] = {
    "BRG-6204": "6204-2RS bilyalı rulman",
    "BRG-6205": "6205-2RS bilyalı rulman",
    "MTR-075": "0,75 kW elektrik motoru",
    "CBL-25": "NYAF 2,5 mm² kablo (100 m makara)",
    "VLV-50": "DN50 küresel vana",
    "PLT-EUR": "Euro palet 1200×800",
    "SNS-PX": "M18 endüktif yaklaşım sensörü",
    "BLT-M8": "M8×30 altıgen cıvata (100 adetlik kutu)",
}
