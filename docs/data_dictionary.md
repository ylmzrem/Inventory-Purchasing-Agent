# Veri Sözlüğü (ERP Veritabanı Şeması)

## 1. `system_meta` (Sistem Referans Bilgileri)
| Sütun | Tip | Açıklama |
|---|---|---|
| `key` | TEXT (PK) | Sistem parametresi anahtarı (Örn: `as_of`) |
| `value` | TEXT | Referans sistem tarihi (`YYYY-MM-DD`); modelin tarih manipülasyonunu önler |

## 2. `fx_rates` (Döviz Kurları)
| Sütun | Tip | Açıklama |
|---|---|---|
| `currency` | TEXT (PK) | Para birimi kodu (`TRY`, `USD`, `EUR`) |
| `rate_to_try` | REAL | İlgili para biriminin TRY karşılığı (`USD=34.20`, `EUR=37.50`) |
| `updated_at` | TEXT | Kur güncelleme zaman damgası (ISO-8601) |

## 3. `products` (Ürünler ve Sipariş Kuralları)
| Sütun | Tip | Açıklama |
|---|---|---|
| `sku` | TEXT (PK) | Benzersiz ürün kodu (Örn: `PRD-001`, `BRG-6204`) |
| `name` | TEXT | Malzeme/ürün adı |
| `unit` | TEXT | Ölçü birimi (`adet`, `metre`, `kg`, `kutu`) |
| `pcs_per_unit` | REAL | Birim başına parça/adet dönüşüm katsayısı (varsayılan `1`) |
| `safety_stock` | REAL | Hedeflenen emniyet stoku miktarı |
| `reorder_point` | REAL | Yeniden sipariş tetikleme seviyesi |
| `min_order_qty` | REAL | Ürün bazlı minimum sipariş miktarı (MOQ) |
| `pack_multiple` | REAL | Sipariş miktarının yuvarlanacağı paket/lot katı |

## 4. `inventory` (Anlık Stok Durumu)
| Sütun | Tip | Açıklama |
|---|---|---|
| `sku` | TEXT (PK, FK) | İlgili ürün kodu (`products.sku`) |
| `physical_stock` | REAL | Depodaki toplam fiziksel miktar |
| `allocated_stock` | REAL | Mevcut üretim/siparişlere ayrılmış (bloke) miktar |
| `updated_at` | TEXT | Stok sayım/güncelleme zaman damgası (ISO-8601) |

## 5. `demand_forecast` (Tarihli Talep Tahmini)
| Sütun | Tip | Açıklama |
|---|---|---|
| `demand_id` | INTEGER (PK) | Talep kayıt kimliği |
| `sku` | TEXT (FK) | İlgili ürün kodu (`products.sku`) |
| `demand_date` | TEXT | İhtiyaç tarihi (`YYYY-MM-DD`) |
| `quantity` | REAL | Talep edilen miktar |
| `is_covered_by_allocation` | INTEGER | `1` ise bloke stokla karşılanmıştır (çift sayım önlenir) |

## 6. `open_orders` (Açık Satın Alma Siparişleri)
| Sütun | Tip | Açıklama |
|---|---|---|
| `po_id` | TEXT (PK) | Satın alma sipariş numarası (`PO-...`) |
| `sku` | TEXT (FK) | İlgili ürün kodu (`products.sku`) |
| `quantity` | REAL | Gelecek sipariş miktarı |
| `expected_date` | TEXT | Depoya beklenen giriş tarihi (`YYYY-MM-DD`) |
| `status` | TEXT | Sipariş durumu (`CONFIRMED`, `IN_TRANSIT`, `DELAYED`) |

## 7. `suppliers`, `supplier_products`, `price_tiers` (Tedarikçi ve Kademeli Fiyatlar)
| Sütun | Tip | Açıklama |
|---|---|---|
| `supplier_id` | TEXT (PK) | Tedarikçi kimliği (`SUP-...`) |
| `name` | TEXT | Tedarikçi firma adı |
| `reliability_score` | REAL | 0–100 arası tedarikçi güvenilirlik puanı |
| `notes` | TEXT | Tedarikçi serbest metin notları (prompt injection testleri dahil) |
| `lead_time_days` | INTEGER | Tedarik süresi (gün) |
| `lead_time_type` | TEXT | Süre hesaplama türü (`business`: iş günü, `calendar`: takvim günü) |
| `min_order_qty` | REAL | Tedarikçi bazlı minimum sipariş miktarı (MOQ) |
| `pack_multiple` | REAL | Tedarikçi bazlı paket/lot katı |
| `freight_fixed` | REAL | Sabit nakliye bedeli |
| `freight_per_unit` | REAL | Birim başına değişken nakliye bedeli |
| `currency` | TEXT | Fiyat ve nakliye para birimi (`TRY`, `USD`, `EUR`) |
| `min_qty` / `max_qty` | REAL | Kademeli fiyat aralığı alt ve üst sınırları |
| `unit_price` | REAL | İlgili miktar kademesi için birim fiyat |

## 8. `purchase_requisitions` (Test Ortamı Satın Alma Talepleri)
| Sütun | Tip | Açıklama |
|---|---|---|
| `req_id` | TEXT (PK) | Talep kimliği (`REQ-...`) |
| `idempotency_key` | TEXT (UNIQUE) | Mükerrer taslak/kayıt engelleme anahtarı |
| `sku` | TEXT | İlgili ürün kodu |
| `supplier_id` | TEXT | Seçilen tedarikçi kimliği |
| `quantity` | REAL | Hesaplanan sipariş miktarı |
| `total_cost` | REAL | Karşılaştırılabilir toplam maliyet |
| `currency` | TEXT | Maliyet para birimi (`TRY`) |
| `as_of_date` | TEXT | Hesaplamanın baz alındığı sistem referans tarihi (`YYYY-MM-DD`) |
| `end_date` | TEXT | Planlama ufku bitiş tarihi (`YYYY-MM-DD`) |
| `required_date` | TEXT | İlk stok açığı / ihtiyaç tarihi (`YYYY-MM-DD`) |
| `expected_delivery_date` | TEXT | Tedarikçi tahmini teslim tarihi (`YYYY-MM-DD`) |
| `rationale` | TEXT | Miktar ve tedarikçi seçim gerekçesi |
| `status` | TEXT | `DRAFT` (taslak), `SAVED` (kaydedildi), `REJECTED` (reddedildi) |
| `data_snapshot_hash` | TEXT | Taslak anındaki stok, talep, açık sipariş, tedarikçi ve kur verilerinin SHA-256 özeti |
| `created_at` | TEXT | Kayıt oluşturulma zaman damgası (ISO-8601) |