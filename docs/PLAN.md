# Kafe KDS Backend — Karar Özeti ve Uygulama Planı

Bu belge, Bitirme Tezi (Kişi 2: Backend, Veritabanı, İş Mantığı ve Simülasyon) kapsamında alınan teknik kararları ve uygulama adımlarını özetler.

## 1. Mimari ve Teknoloji Seçimi

- **Dil ve Çatı:** Python 3.12, FastAPI, Uvicorn, Pydantic v2 (`pydantic-settings`).
- **Veritabanı ve ORM:** PostgreSQL 17.6 (Docker Compose üzerinden `5433` portunda), SQLAlchemy 2.0 (sync, `psycopg` v3), Alembic migration yönetimi.
- **Taşınabilirlik:** Veritabanı modelleri standart SQLAlchemy tipleriyle (`native_enum=False`) tasarlanmıştır; birim/entegrasyon testleri varsayılan olarak bellek içi veya dosya SQLite üzerinde hızlı koşar, `TEST_DATABASE_URL` verildiğinde PostgreSQL üzerinde doğrulanır.
- **Hesaplama Çekirdeği (`kds.core`):** Veritabanından tamamen bağımsız saf Python fonksiyonlarıdır. Hem REST API servisleri hem de NumPy/SciPy tabanlı simülasyon motoru aynı formülleri kullanır.
- **Zaman ve Sayısal Hassasiyet:** Tek şubeli kafe kapsamı nedeniyle zaman damgaları `Europe/Istanbul` yerel saatinde naive `datetime` olarak saklanır (`kds/clock.py`). DB sütunları `Numeric` (miktar `18,6`, birim fiyat `18,8`, para `12,2`), çekirdek hesaplamalar yuvarlamasız `float`, API yanıtları ise para/miktar için 2, oranlar (marj, pay) için 4 ondalık basamağa yuvarlanır.

## 2. İş Kuralları ve Kesinleşmiş Kararlar

- **İsimlendirme:** Tüm veritabanı tabloları, sütunlar, API uç noktaları ve kod tanımlayıcıları İngilizce; ürün ve ham madde adları gibi veri içerikleri Türkçedir. Tezdeki Türkçe adlarla eşleme `docs/naming_map.md` dosyasındadır.
- **Birim Fiyat Türetme:** Birim fiyat her zaman `package_price / package_size` üzerinden hesaplanır (ör. Süt 980 TL / 12.000 ml = 0,0816667 TL/ml).
- **Satış ve Yetersiz Stok:**
  - `POST /sales` tek bir veritabanı transaction'ı içinde çalışır. İlgili ham maddeler `SELECT ... FOR UPDATE` ile kilitlenir. Herhangi bir ham madde yetersizse **409 `INSUFFICIENT_STOCK`** hatası döndürülür, eksik ham maddeler listelenir ve işlemin tamamı geri alınır (rollback).
  - `POST /data/import/sales` (CSV içe aktarımı) ise kesintisiz simülasyon/test aktarımı için *lenient* modda çalışır: mevcut stok kadar düşülür, karşılanamayan kısım `unmet_demands` tablosuna kaydedilir.
- **Parti (Lot), FIFO ve SKT:**
  - Stoklar `stock_lots` tablosunda `received_date` ve `expiry_date = received_date + shelf_life_days` ile tutulur. `date < expiry_date` iken parti kullanılabilir kabul edilir.
  - Her stok değiştiren işlemden önce ve `GET /stock/status`, `GET /dashboard` sorgularından önce son kullanma tarihi dolmuş partiler otomatik olarak `SPOILAGE` hareketiyle sıfırlanır. Ayrıca `POST /stock/expire` uç noktası da sunulur.
  - Tüketim `received_date, id` sırasıyla FIFO olarak düşülür.
- **Sipariş Önerisi Yaşam Döngüsü:**
  - `PENDING` → `APPROVED` (yoldaki sipariş sayılır, $IP = I + O$ hesabına dahil edilir) → `RECEIVED` (mal kabulle kapanır) veya `REJECTED`.
  - Aynı ham madde için açık (`PENDING` veya `APPROVED`) bir öneri varken ikinci bir öneri üretilmez (partial unique index ile garanti altına alınır).
- **Günlük Ortalama Tüketim ($\bar{d}_j$):**
  - İlk satıştan referans tarihe (son satış günü, yoksa bugün) kadar geçen gün sayısı 14'ten azsa planlanan günlük satışlardan ($\sum s_i b_{ij}$) hesaplanır.
  - 14. günden itibaren son en fazla 28 takvim günündeki gerçekleşen satış tüketimi + karşılanamayan talep toplamının pencere gün sayısına bölünmesiyle hareketli ortalamaya geçilir.

## 3. Fazlar ve Teslimatlar

1. **Adım 0 — İskelet ve Örnek Veri:** Proje yapısı, Docker/uv kurulumu, Excel ve Ek B'den türetilen seed CSV'leri ve golden test dosyaları.
2. **Adım 1 — Çekirdek Formüller:** `kds.core` modülü ve Ek A elle çözülmüş örneklerle birim testler.
3. **Adım 2 — Faz 1 API (G1–G5):** Ham madde, ürün, reçete, anlık maliyet/marj hesabı, fiyat geçmişi, kritik marj uyarısı, ayarlar.
4. **Adım 3 — Faz 2 API (G6–G12):** Satışla tek işlemde FIFO stok düşümü, mal kabul, fire/sayım düzeltmesi, otomatik SKT bozulması, ROP/EOQ sipariş önerisi ve karar akışı, gösterge paneli, CSV içe/dışa aktarım.
5. **Adım 4 — Faz 3 API (G13–G14):** ABC analizi (Pareto) ve veritabanını değiştirmeyen zam senaryosu motoru.
6. **Adım 5 — Simülasyon ve İstatistik:** 30 tekrarlı sentetik talep üretici, P1/P2/P3 günlük simülasyonu, duyarlılık analizleri, Wilcoxon işaretli sıralar testi ve %95 bootstrap güven aralığı.
