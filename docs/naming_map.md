# İsimlendirme Eşleme Tablosu (İngilizce Kod ↔ Türkçe Tez)

Kod tabanı, veritabanı şeması ve REST API uç noktaları İngilizce tanımlayıcılarla yazılmıştır; içerik verileri (ürün/ham madde adları ve uyarı mesajları) Türkçedir. Bu tablo tezdeki Tablo 2.2 ve Şekil 2.3 (ER diyagramı) ile birebir eşleştirmeyi sağlar.

## 1. Veritabanı Tabloları (Şekil 2.3 ER Diyagramı)

| Kod / DB Tablosu | Tez ER Tablosu | Açıklama |
|---|---|---|
| `ingredients` | `HAM_MADDE` | Ham madde tanımları ve paket/fire/tedarik/raf ömrü parametreleri |
| `products` | `URUN` | Menü ürünleri, KDV dahil fiyat ve planlanan günlük satış |
| `recipe_items` | `RECETE_SATIRI` | Ürün ağacı (BOM) satırları (`net_quantity`) |
| `price_history` | `FIYAT_GECMISI` | Ham madde fiyat değişim kayıtları |
| `sales` | `SATIS` | Satış başlık kayıtları (`sold_at`, `total_amount`, `source`) |
| `sale_items` | `SATIS_KALEMI` | Satılan ürün kalemleri ve anlık fiyat/maliyet snapshot'ları |
| `stock_lots` | `STOK_PARTISI` | Teslim ve son kullanma tarihli stok partileri |
| `stock_movements` | `STOK_HAREKETI` | Tüm stok hareketleri (`SALE`, `RECEIPT`, `WASTE`, `COUNT_ADJUSTMENT`, `SPOILAGE`) |
| `purchase_suggestions` | `SIPARIS_ONERISI` | ROP/EOQ temelli sipariş önerileri ve onay durumları |
| `settings` | *(Yeni)* | Model parametreleri (`z`, `h`, `m_min`, `k`, `CV`, ABC sınırları, `order_policy`) |
| `unmet_demands` | *(Yeni)* | CSV içe aktarımında stok yetmediğinde kaydedilen karşılanamayan talep |

## 2. Temel Sütun Eşlemeleri

- `ingredients`: `code`→`kod`, `name`→`ad`, `unit`→`birim`, `package_size`→`paket_miktari`, `package_price`→`paket_fiyati`, `waste_rate`→`fire_orani`, `lead_time_days`→`tedarik_suresi`, `order_cost`→`siparis_maliyeti`, `shelf_life_days`→`raf_omru`
- `products`: `code`→`kod`, `name`→`ad`, `menu_price`→`menu_fiyati`, `planned_daily_sales`→`planlanan_gunluk_satis`, `active`→`aktif`
- `recipe_items`: `product_id`→`urun_id`, `ingredient_id`→`ham_madde_id`, `net_quantity`→`net_miktar`
- `stock_lots`: `ingredient_id`→`ham_madde_id`, `received_date`→`giris_tarihi`, `expiry_date`→`son_kullanma_tarihi`, `initial_quantity`→`baslangic_miktari`, `remaining_quantity`→`kalan_miktar`
- `stock_movements`: `ingredient_id`→`ham_madde_id`, `lot_id`→`parti_id`, `sale_id`→`satis_id`, `type`→`tur`, `quantity`→`miktar`, `occurred_at`→`tarih`
- `purchase_suggestions`: `ingredient_id`→`ham_madde_id`, `quantity`→`miktar`, `status`→`durum`, `created_at`→`olusturma_tarihi`, `expected_delivery`→`beklenen_teslim`

## 3. API Uç Noktaları (Tez Tablo 2.2 ve G1–G14)

| Yöntem | API Uç Noktası | Tez Tablo 2.2 Karşılığı | İşlevsel Gereksinim |
|---|---|---|---|
| `GET`, `POST` | `/ingredients` | `/ham-maddeler` | G1 |
| `GET` | `/ingredients/price-history` | *(Ek — tüm fiyat geçmişi)* | G4 |
| `GET`, `PUT`, `DELETE` | `/ingredients/{id}` | `/ham-maddeler/{id}` | G1, G4 |
| `GET` | `/ingredients/{id}/price-history` | *(Ek)* | G4 |
| `GET`, `POST` | `/products` | `/urunler` | G2 |
| `GET`, `PUT`, `DELETE` | `/products/{id}` | *(Ek)* | G2 |
| `GET`, `PUT` | `/products/{id}/recipe` | `/urunler/{id}/recete` | G2 |
| `POST` | `/products/recipe-preview` | *(Ek — Şekil 2.5 önizleme)* | G2, G3 |
| `GET` | `/products/costs` | `/urunler/maliyet` | G3, G5 |
| `POST`, `GET` | `/sales` | `/satislar` | G6, G9 |
| `GET` | `/sales/{id}` | *(Ek — tek satış detayı)* | G6 |
| `POST` | `/stock/receipts` | `/stok/mal-kabul` | G7 |
| `POST` | `/stock/adjustments` | `/stok/duzeltme` | G7 |
| `POST` | `/stock/expire` | *(Ek — manuel SKT düşümü)* | G7 |
| `GET` | `/stock/status` | `/stok/durum` | G8, G9 |
| `GET` | `/stock/lots`, `/stock/movements`, `/stock/unmet-demands` | *(Ek — parti/hareket/karşılanamayan talep)* | G7, G8, G12 |
| `GET` | `/purchase-suggestions` | `/siparis-onerileri` | G9 |
| `GET` | `/purchase-suggestions/{id}` | *(Ek — tek öneri detayı)* | G9 |
| `POST` | `/purchase-suggestions/evaluate` | *(Ek — toplu öneri kontrolü)* | G9 |
| `POST` | `/purchase-suggestions/{id}/decision` | `/siparis-onerileri/{id}/karar` | G10 |
| `GET` | `/dashboard` | `/gosterge-paneli` | G11 |
| `POST` | `/data/import/sales` | `/veri/ice-aktar` | G12 |
| `GET` | `/data/export/{dataset}` | `/veri/disa-aktar` | G12 |
| `GET` | `/analysis/abc` | `/analiz/abc` | G13 |
| `POST` | `/scenarios/price-increase` | `/senaryolar/zam` | G14 |
| `GET`, `PUT` | `/settings` | *(Ek — model parametreleri)* | G5, G8, G9, G13 |
| `POST` | `/admin/seed` | *(Ek — geliştirme veri sıfırlama)* | — |
| `GET` | `/health` | *(Ek — sağlık kontrolü)* | — |
