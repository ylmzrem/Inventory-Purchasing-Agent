# 📦🤖 Inventory and Purchasing Support Assistant (Group 6)

* 🎓 **Course:** LLM Fundamentals and AI Agent Development
* 🔗 **Repository:** `inventory-purchasing-agent`
* 🏗️ **Architecture:** Single-Agent LLM + Deterministic Python Tools

---

# 🇬🇧 ENGLISH DOCUMENTATION

## 1. 🎯 Project Objective

This project implements a **Single-Agent LLM-based AI Assistant** designed to support inventory management and purchasing operations for a single business and warehouse. Using inventory, dated demand, open purchase orders, and supplier datasets, the agent identifies net material requirements, evaluates eligible suppliers on a comparable cost and delivery basis, and prepares purchase requisition drafts.

> ⚠️ **Core Design Principle:** The LLM acts strictly as an orchestrator (interpreting user intent, asking clarifying questions, selecting tools, and explaining results with evidence). All numerical calculations, date projections, and eligibility checks are executed deterministically via Python code. Requisitions are logged into a test environment **only after explicit user approval** and never modify physical stock or trigger real orders.

---

## 2. 👥 Team Members & Roles

| 🆔 Student ID | 👤 Name | 🎯 Primary Role |
| :--- | :--- | :--- |
| **2204012301** | **İrem YILMAZ** | 📊 Data Architecture, Calculation Engine & Baseline |
| **2304010611** | **Hande Reyyan FİDAN** | 🧠 Agent Architecture, Tool Integration & State Management |
| **2404010546** | **Eren KAYNAK** | 🧪 Testing Suite, Demo Interface & Technical Report |

### 📋 Detailed Role Breakdown

#### 📊 1. İrem YILMAZ (`2204012301`) — Data Architecture, Calculation Engine & Baseline
* 🗄️ **Synthetic Data & Dictionary:** Designs and generates realistic synthetic datasets (products, physical/allocated stock, dated demand, open orders, suppliers) along with a comprehensive Data Dictionary.
* 🔍 **Retrieval Tools:** Implements inventory, demand, and open-order query functions with strict data timestamp and validity checks.
* 🧮 **Deterministic Calculation Engine:** Codes date-by-date inventory projections (preventing mid-horizon stockouts), anti-double counting logic, safety stock rules, and MOQ/pack multiple rounding.
* 📏 **Rule-Based Baseline:** Develops the non-LLM deterministic baseline script for benchmarking accuracy and cost efficiency.

#### 🧠 2. Hande Reyyan FİDAN (`2304010611`) — Agent Architecture, Tool Integration & State Management
* 🤖 **Single-Agent Orchestration:** Designs the LLM agent loop, system prompts, clarifying question flows, and context-aware follow-up handling.
* ⚖️ **Supplier Comparison & Requisition Tools:** Implements multi-currency/freight cost normalization, lead-time eligibility checks, and draft/test requisition logging.
* 🔄 **State & Human-in-the-Loop:** Manages draft versions, assumptions, and explicit user approval gates; performs real-time data freshness re-checks right before logging.
* 🛡️ **Security & Architecture:** Implements idempotency (preventing duplicate records), retry/step limits, prompt injection defenses against malicious supplier notes, and creates the system workflow diagram.

#### 🧪 3. Eren KAYNAK (`2404010546`) — Testing Suite, Demo Interface & Technical Report
* 📝 **20+ Edge-Case Scenarios:** Designs at least 20 test scenarios covering mid-horizon shortages, missing units, late open orders, currency/freight variations, withheld approvals, stale data, and prompt injections, paired with manually verified ground-truth results.
* 📈 **Automated Evaluation Suite:** Builds the evaluation runner comparing Agent vs. Baseline across task success rate, calculation accuracy, latency, token cost, and safe stopping behavior.
* 💻 **Interactive Demo UI:** Develops the live presentation interface (Streamlit) displaying chat interactions, tool calls, and approval summaries.
* 📄 **Technical Report & Docs:** Compiles the final technical report, setup guides, and evaluation tables.

---

## 3. ✨ Key Features & Architecture

* 💬 **Request Interpretation & Clarification:** Identifies materials, planning horizon, required-by dates, and budget constraints; asks the user when critical parameters (e.g., units or dates) are missing.
* 🧮 **Deterministic Calculation Engine:**
  * Distinguishes physical, allocated/blocked, and available inventory (`Available = Physical - Allocated`).
  * Prevents double counting between allocated stock and horizon demand.
  * Performs **date-by-date inventory projections** to detect mid-horizon stockouts that aggregate balances might hide.
  * Applies safety stock targets, Minimum Order Quantities (MOQ), and pack multiples.
* 🚚 **Supplier Comparison:** Evaluates lead times (business/calendar days), budget compliance, currency conversions, and freight costs on a common basis. Rejects cheap options that fail mandatory delivery deadlines.
* 🔒 **State & Safety Management:**
  * Maintains retrieved records, assumptions, draft versions, and approval status in state.
  * **Data Freshness Check:** Re-verifies stock and pricing at the moment of approval; requests renewed approval if values have changed.
  * **Idempotency & Prompt Injection Defense:** Prevents duplicate requisition logging and ignores misleading instructions embedded inside supplier notes.

---

## 4. 📂 Folder Structure

```text
inventory-purchasing-agent/
├── 📁 data/                # Synthetic datasets (JSON/CSV/SQLite), generator script & data dictionary
├── 📁 src/
│   ├── 📁 tools/           # Tool functions: inventory, calculation, supplier comparison, requisition
│   ├── 📁 agent/           # Single-agent orchestration, prompts, state management & guardrails
│   └── 🐍 baseline.py      # Rule-based deterministic baseline for benchmarking
├── 📁 tests/               # 20+ test scenarios, ground-truth calculations & evaluation runner
├── 📁 docs/                # Architecture/workflow diagrams & technical report
├── 🖥️ app.py               # Interactive demo UI (Streamlit)
├── 🔑 .env.example         # Environment variable template (API keys)
├── 📦 requirements.txt     # Python dependencies
└── 📘 README.md            # Project documentation
```

---

## 5. 🚀 Setup & Installation

Use Python 3.12 for the tested configuration. From the repository root, create a virtual environment and activate it before installing dependencies.

```bash
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m streamlit run app.py
```

The demo uses the included scenario catalogue. No database setup is needed. Select **Form ile planla** for offline operation. For live chat, copy `.env.example` to `.env` and set **one** server-side key. The provider order is Evren, Groq, OpenAI. Restart Streamlit and choose **Yapay zekâ ile sohbet**. Live requests send the conversation and synthetic tool results to the provider and may consume credits.

```bash
python -m pytest -q
python tests/run_evaluation.py --systems scripted,baseline,reference
python tests/run_evaluation.py --systems agent,baseline --workers 4
```

Scripted runs exercise real Python tools with predetermined model actions. Only the live agent evaluates language understanding. See the [technical report](docs/technical_report.md), [measured results](docs/evaluation_results.md) and [evaluation plan](docs/evaluation_plan.md).

# 📦🤖 Stok ve Satın Alma Destek Asistanı (Grup 6)

* 🎓 **Ders:** LLM Fundamentals and AI Agent Development
* 🔗 **Depo:** `inventory-purchasing-agent`
* 🏗️ **Mimari:** Tek-Agent (Single-Agent) LLM + Deterministik Python Araçları

---

# 🇹🇷 TÜRKÇE DOKÜMANTASYON

## 1. 🎯 Projenin Amacı

Bu proje; tek bir işletme ve tek bir depo için stok yönetimi ve satın alma süreçlerini destekleyen **Tek-Agent (Single-Agent) mimarisine sahip LLM tabanlı bir Yapay Zeka Asistanı** geliştirmeyi amaçlamaktadır. Sistem; mevcut stok, tarihli talep, açık siparişler ve tedarikçi verilerini kullanarak net malzeme ihtiyaçlarını belirler, uygun tedarikçileri ortak maliyet ve teslim süresi temelinde karşılaştırır ve satın alma talebi taslağı hazırlar.

> ⚠️ **Temel Tasarım İlkesi:** LLM yalnızca orkestratör olarak kullanılır (kullanıcı isteğini anlama, eksik bilgiyi sorma, uygun araçları seçme ve sonuçları verilerle açıklama). Tüm sayısal hesaplamalar, tarih projeksiyonları ve uygunluk kontrolleri Python kodu üzerinden deterministik olarak yapılır. Satın alma talepleri **yalnızca kullanıcının açık onayından sonra** test ortamına kaydedilir; fiziksel stoğu artırmaz ve gerçek siparişe dönüşmez.

---

## 2. 👥 Ekip Üyeleri ve Roller

| 🆔 Öğrenci No | 👤 Ad Soyad | 🎯 Ana Rol |
| :--- | :--- | :--- |
| **2204012301** | **İrem YILMAZ** | 📊 Veri Mimarisi, Hesaplama Motoru ve Baseline |
| **2304010611** | **Hande Reyyan FİDAN** | 🧠 Agent Mimarisi, Araç Entegrasyonu ve Durum Yönetimi |
| **2404010546** | **Eren KAYNAK** | 🧪 Test Süiti, Demo Arayüzü ve Teknik Rapor |

### 📋 Detaylı Görev Dağılımı

#### 📊 1. İrem YILMAZ (`2204012301`) — Veri Mimarisi, Hesaplama Motoru ve Baseline
* 🗄️ **Sentetik Veri ve Veri Sözlüğü:** Gerçekçi sentetik veri setlerini (ürünler, fiziksel/ayrılmış stok, tarihli talep, açık siparişler, tedarikçiler) ve kapsamlı Veri Sözlüğü'nü hazırlar.
* 🔍 **Sorgulama Araçları:** Veri tarihi ve geçerlilik kontrollerini içeren stok, talep ve açık sipariş sorgulama fonksiyonlarını kodlar.
* 🧮 **Deterministik Hesaplama Motoru:** Ara dönem stok tükenmelerini yakalayan gün bazlı stok projeksiyonunu, çift sayım önleme mantığını, emniyet stoku kurallarını ve MOQ/paket katı yuvarlamalarını yazar.
* 📏 **Kural Tabanlı Baseline:** Karşılaştırma (benchmark) testleri için LLM kullanmayan kural tabanlı baseline scriptini geliştirir.

#### 🧠 2. Hande Reyyan FİDAN (`2304010611`) — Agent Mimarisi, Araç Entegrasyonu ve Durum Yönetimi
* 🤖 **Tek-Agent Orkestrasyonu:** LLM agent döngüsünü, sistem promptlarını, eksik bilgi sorma akışlarını ve bağlam tabanlı takip sorularını tasarlar.
* ⚖️ **Tedarikçi Karşılaştırma ve Talep Araçları:** Döviz kuru/nakliye dahil maliyet normalizasyonunu, teslim süresi uygunluk kontrollerini ve taslak/test talep kaydı araçlarını kodlar.
* 🔄 **Durum (State) ve Onay Akışı:** Taslak sürümlerini, varsayımları ve açık kullanıcı onay mekanizmasını yönetir; kayıt anında verilerin değişip değişmediğini yeniden kontrol eder.
* 🛡️ **Güvenlik ve Mimari Şema:** Mükerrer kayıt önleme (idempotency), adım/tekrar deneme sınırları, tedarikçi notlarındaki prompt injection saldırılarına karşı korumaları ekler ve sistem iş akışı diyagramını çizer.

#### 🧪 3. Eren KAYNAK (`2404010546`) — Test Süiti, Demo Arayüzü ve Teknik Rapor
* 📝 **20+ Uç Durum Test Senaryosu:** Ara dönem stok bitmesi, eksik birim, geç açık sipariş, kur/nakliye farkları, onay reddi, onay öncesi veri değişimi ve prompt injection durumlarını kapsayan en az 20 senaryoyu ve elle doğrulanmış beklenen sonuçlarını hazırlar.
* 📈 **Otomatik Değerlendirme Paketi:** Agent ve Baseline sistemlerini görev başarı oranı, hesaplama doğruluğu, yanıt süresi, model maliyeti ve doğru durma davranışı açısından kıyaslayan test scriptini yazar.
* 💻 **Canlı Demo Arayüzü:** Sohbet akışını, arka plandaki araç çağrılarını ve onay özetlerini görselleştiren canlı sunum arayüzünü (Streamlit) geliştirir.
* 📄 **Teknik Rapor ve Dokümantasyon:** Nihai teknik raporu, kurulum kılavuzlarını ve test karşılaştırma tablolarını derler.

---

## 3. ✨ Temel Özellikler ve Mimari

* 💬 **Talebi Anlama ve Eksik Bilgi Toplama:** Ürünleri, planlama dönemini, ihtiyaç tarihini ve bütçe sınırlarını belirler; tarih veya birim gibi kritik bilgiler eksikse kullanıcıya sorar.
* 🧮 **Deterministik Hesaplama Motoru:**
  * Fiziksel stok, ayrılmış/bloke stok ve kullanılabilir stoğu ayırt eder (`Kullanılabilir = Fiziksel - Ayrılmış`).
  * Ayrılmış stok ile dönem talebi arasındaki çift sayımı (double counting) önler.
  * Dönem sonu toplamının ara tarihteki stok yetersizliğini gizlememesi için **gün bazlı tarihli stok projeksiyonu** yapar.
  * Hedef emniyet stoku, Minimum Sipariş Miktarı (MOQ) ve paket katı yuvarlama kurallarını uygular.
* 🚚 **Tedarikçi Karşılaştırma:** Teslim sürelerini (iş/takvim günü), bütçe uygunluğunu, döviz kurlarını ve nakliye maliyetlerini ortak bir temelde değerlendirir. Zorunlu teslim tarihine yetişemeyen ucuz seçenekleri uygunmuş gibi seçmez.
* 🔒 **Durum (State) ve Güvenlik Yönetimi:**
  * Sorgulanan kayıtları, hesaplama varsayımlarını, taslak sürümlerini ve onay durumunu hafızada tutar.
  * **Veri Güncelliği Kontrolü:** Onay anında stok ve fiyat verilerini yeniden kontrol eder; değerler değiştiyse kayıt oluşturmayıp yeniden onay ister.
  * **Mükerrer İşlem ve Prompt Injection Koruması:** Aynı talebin birden fazla kez kaydedilmesini engeller ve tedarikçi notlarının içine gizlenmiş yanıltıcı komutları (prompt injection) yok sayar.

---

## 4. 📂 Klasör Yapısı

```text
inventory-purchasing-agent/
├── 📁 data/                # Sentetik veri setleri (JSON/CSV/SQLite), üretim scripti ve veri sözlüğü
├── 📁 src/
│   ├── 📁 tools/           # Araç fonksiyonları: stok, hesaplama, tedarikçi karşılaştırma, talep kaydı
│   ├── 📁 agent/           # Tek-agent döngüsü, sistem promptları, state yönetimi ve güvenlik kuralları
│   └── 🐍 baseline.py      # Kıyaslama (benchmark) için kural tabanlı baseline scripti
├── 📁 tests/               # 20+ test senaryosu, elle doğrulanmış sonuçlar ve değerlendirme scripti
├── 📁 docs/                # Mimari/iş akışı diyagramları ve kısa teknik rapor
├── 🖥️ app.py               # Canlı demo arayüzü (Streamlit)
├── 🔑 .env.example         # Ortam değişkenleri şablonu (API anahtarları)
├── 📦 requirements.txt     # Gerekli Python kütüphaneleri
└── 📘 README.md            # Proje dokümantasyonu
```

---

## 5. 🚀 Kurulum ve Çalıştırma

Python 3.12 ile doğrulandı. Depo kökünde çalıştırın.

```bash
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m streamlit run app.py
```

**Form ile planla** doğrudan 24 örnek veri setiyle çalışır. Ek veritabanı kurulumuna gerek yoktur. Uygulamayı tek başına kurmak için `requirements.txt` yeterlidir.

**Yapay zekâ ile sohbet** için `.env.example` dosyasını `.env` adıyla kopyalayıp yalnızca bir anahtar tanımlayın. Öncelik sırası `EVREN_API_KEY`, `GROQ_API_KEY`, `OPENAI_API_KEY` şeklindedir. Evren için varsayılan model `qwen3.8-flash-next` olup `EVREN_MODEL` ile değiştirilebilir. Uygulamayı yeniden başlatın. Sohbet ve sentetik araç çıktıları sağlayıcıya gönderilir ve kredi tüketebilir. Anahtarı Git'e eklemeyin.

### Sunum akışı

Sol menüden **Sunum modu** seçeneğini açın. Bu ayar, taslağı ve sohbeti koruyarak teknik sekmeleri gizler. Hızlı örnekler ile satın alma planına, geç teslimata veya fiyat değişikliğine geçebilirsiniz. **Form ile planla** çevrimdışı çalışır. **Yapay zekâ ile sohbet** modunda Türkçe örneği tek düğmeyle gönderebilirsiniz. Mod veya senaryo değişikliği oturumu temizler.

Sunum modunu kapattığınızda **Değerlendirme** sekmesinden test çalıştırabilir ve CSV indirebilirsiniz. Arayüzde üretilen rapor yalnızca oturum belleğinde kalır. Kalıcı raporlar için aşağıdaki komut satırı koşucusunu kullanın.

1. S02 ile başlayın. **İhtiyacı hesapla ve taslak hazırla** düğmesi 150 adetlik SUP-A önerisini ve 6.725 TL toplamı gösterir. Tedarikçi tablosunda diğer seçeneklerin teslim tarihlerini inceleyin.
2. S20'ye geçip planı oluşturun. **S20 fiyat değişikliğini uygula** düğmesine ve ardından v1 onayına basın. Kayıt sayısı sıfırda kalır. 6.950 TL tutarındaki v2 için yeni onay gerekir.
3. v2'yi onaylayın. Tek test kaydını ve araç izini gösterin. Sıfırlama, senaryo veya mod değişikliği oturumdaki test kayıtlarını temizler. Fiziksel stok değişmez.
4. Canlı sohbet için S02'de “BRG-6204 için 29 Aralık 2026 tarihine kadar satın alma taslağı hazırla” yazın. Onay öncesinde miktarı, teslim tarihini ve toplamı kontrol edin.

### Test ve ölçüm

```bash
python -m pytest -q
python tests/run_evaluation.py --systems scripted,baseline,reference
python tests/run_evaluation.py --systems agent --scenarios S02,S20
python tests/run_evaluation.py --systems agent,baseline --workers 4
```

Canlı araç seçimi testleri anahtarın kabuk ortamında tanımlı olmasını gerektirir. Koşucu ve uygulama ayrıca `.env` dosyasını okur. Koşucu sonuçları `tests/results/<zaman>/` altında Markdown, CSV ve JSON olarak üretir. JSON, konuşma dökümlerini içerir. Anahtarsız çalışmada canlı sistem atlanır.

[Teknik rapor](docs/technical_report.md) · [Ölçüm tabloları](docs/evaluation_results.md) · [Değerlendirme planı](docs/evaluation_plan.md) · [Mimari](docs/architecture.md) · [Veri sözlüğü](docs/data_dictionary.md)
