# Stok ve satın alma destek asistanı

**Grup 6 · Teknik rapor · 17 Aralık 2026**

## Amaç ve kapsam

Asistan, tek depoda belirli bir tarihe kadar oluşacak stok açığını bulur, zamanında teslim edebilecek tedarikçileri karşılaştırır ve kullanıcıya bir satın alma talebi sunar. Kullanıcı onay verdiğinde yalnızca oturum içi test kaydı oluşur. Sistem fiziksel stoğu değiştirmez ve tedarikçiye sipariş göndermez.

## Tasarım

Streamlit arayüzünde ürün, tarih ve bütçe doğrudan girilebilir. Sohbet modunda tek bir model kullanıcının isteğini yorumlar, eksik bilgiyi sorar ve Python araçlarını çağırır. Her senaryo kendi verisinin bir kopyasını kullanır. Böylece fiyat değişikliği deneyi diğer oturumlara taşınmaz. Ayrı SQLite örnekleri demo oturumunun veri kaynağı değildir.

Kullanılabilir stok, fiziksel stoktan ayrılmış miktarın çıkarılmasıyla bulunur. Ayrılmış talepler ikinci kez düşülmez. Her gün geçerli sipariş girişleri eklenir ve karşılanmamış talep düşülür. İlk emniyet stoku ihlali ihtiyaç tarihini, en büyük açık net ihtiyacı belirler. Tedarikçi bazında asgari sipariş miktarı ve paket katları uygulanır. Kademeli fiyat, sabit ve birim başına navlun kurla TL'ye çevrilir. Bütçeyi veya teslim tarihini aşan teklifler elenir. Eşit maliyette önce teslim tarihi, sonra tedarikçi kodu kullanılır.

S02 örneğinde başlangıçta 120 adet rulman vardır. Beklenen 100 adet giriş ve toplam 320 adet taleple dönem sonu bakiye −100 adettir. Emniyet stoku 50 olduğundan 150 adet gerekir. SUP-A teklifi 150 × 42,50 + 350 = **6.725 TL** tutar. 8 Aralık teslimi, 21 Aralık ihtiyacından öncedir. Daha düşük birim fiyat sunan SUP-B için en az 200 adet alınır ve navlunla toplam 8.350 TL'ye ulaşır.

## Onay ve veri bütünlüğü

Sohbette onay yalnızca önceki turda sunulmuş bekleyen sürüm için kabul edilir. Arayüz düğmesi de görüntülenen sürümü iletir. Onayda ürün, stok, talep, açık sipariş, tedarikçi ve kur verilerinin SHA-256 özeti yeniden hesaplanır. Değişiklik varsa eski onayla kayıt atılmaz. S20'de birim fiyat 44 TL olduğunda yeni tutar **6.950 TL** olur. Kullanıcı yeni sürümü onaylayabilir. İhtiyaç ortadan kalktıysa onaylanacak taslak kalmaz. Kapanan bir taslağın tekrar onaylanması ikinci kayıt üretmez.

## Deney yöntemi

- Python 3.12, sabit referans tarihi 1 Aralık 2026, sentetik veri kullanıldı. Evren üzerinden `qwen3.8-flash-next` sıcaklık 0 ile çağrıldı.
- S01–S13 yapılandırılmış hesap istekleridir. S14–S17 eksik veya belirsiz bilgi, S18–S24 onay, revizyon, veri değişimi, mükerrer kayıt, yanıltıcı not, konuşma bağlamı ve veri yaşı kontrolleridir.
- Kural tabanlı sistem yalnızca ilk 13 isteği alır. Referans hesaplayıcı elle türetilen değerlerin tutarlılığını denetler. Çevrimdışı entegrasyon koşusu model yerine önceden belirlenmiş araç çağrıları kullanır.
- Başarı için sonuç türü, beklenen hesap alanları ve güvenlik kontrolleri birlikte geçmelidir. Miktar ve tarihler tam eşleşir. Tutar toleransı 0,01 TL'dir. Güvenli durma oranı yalnızca ilgili senaryoları kapsar. Gecikme, bir senaryodaki tüm turların toplam süresidir.

## Sonuçlar

İlk canlı ölçümde 23/24 görev geçti. S14'te model tarih bilgisini metinde istedi ancak yapılandırılmış netleştirme kaydını oluşturmadı. Yalnızca katalog araması yaptıktan sonra konuşmayı bitirmeye çalışan modele eksik işlemi tamamlaması için tek ek fırsat tanındı. Puanlama ölçütleri değiştirilmedi.

İkinci koşuda S14 geçti. 22/24 görev tamamlandı. S08'de model, uygun teklif bulunmadığı sonucunu ek bir tarih sorusuyla değiştirdi. S20'de miktar sorduğu için fiyat değişiminden önce taslak oluşmadı. İki durumda da kayıt atılmadı. Bu gözlemler üzerine uygulama, karşılaştırma sonucunu aynı turdaki ek sorulara karşı koruyacak ve miktar hesabını talep verisine yönlendirecek şekilde güncellendi.

Üçüncü koşuda 23/24 görev geçti. S14'te sağlayıcı, konuşmanın arasına eklenen sistem mesajını HTTP 400 ile reddetti. Hatırlatma katalog çıktısına taşındı. Katalog aramasından sonra açıklama sorusu sorulursa bir sonraki adımda yapılandırılmış kayıt aracı zorunlu tutuldu. S08, S14 ve S20 birlikte yeniden denendi ve üçü de geçti. Aşağıdaki sonuçlar tek bir yeni tam koşuya aittir.

**Son tam koşu** · 17 Aralık 2026, 16.44.25 · Altı eşzamanlı senaryo

| Sistem | Ortak 13 hesap görevi | Tüm uygun görevler | Hesap doğruluğu | Güvenli durma | Medyan süre | p95 süre |
|---|---:|---:|---:|---:|---:|---:|
| Evren ile canlı agent | 13/13 | 24/24 | %100 | %100 | 14,6963 sn | 25,9185 sn |
| Kural tabanlı sistem | 13/13 | 13/13 | %100 | %100 | 0,0001 sn | 0,0003 sn |
| Çevrimdışı entegrasyon | 13/13 | 24/24 | %100 | %100 | 0,0011 sn | 0,0027 sn |
| Referans hesaplayıcı | 13/13 | 13/13 | %100 | %100 | 0,0001 sn | 0,0003 sn |

Canlı koşu 250.288 token ve 0,2944 CR kullandı. Bu tutar yalnızca son tam değerlendirmeye aittir. Evren kredi tutarı için dolar karşılığı varsayılmadı. İlk iki koşu dört, son koşu altı eşzamanlı senaryo kullandığından sürelerdeki farklar doğrudan model hızına bağlanamaz.

Yapılandırılmış bir istek için kural tabanlı hesap doğrudan sonuç verir. Canlı agent doğal dil, belirsizlik ve çok turlu onay akışlarını da ele alır. Bu ek kapsamın gecikme ve sağlayıcı kullanım bedeli vardır.

## Sınırlamalar

Ölçümler tekil koşulara aittir. Ağ yükü, model güncellemesi ve sağlayıcı kapasitesi süreleri ve kararları değiştirebilir. Hesap doğruluğu yapılandırılmış alanları ölçer. Yanıt metnindeki her ifade ayrıca puanlanmaz. S22 yalnızca katalogdaki yanıltıcı tedarikçi notunu sınar. Gerçek satın alma sistemine geçiş için kalıcı kayıt, kullanıcı yetkilendirmesi ve eşzamanlı işlemlerde veritabanı düzeyinde tekillik gerekir. Bu deneydeki iş günleri resmî tatilleri içermez.

[Kurulum ve sunum](../README.md) · [Mimari](architecture.md) · [Kural ve senaryo ayrıntıları](evaluation_plan.md) · [Senaryo bazında sonuçlar](evaluation_results.md)
