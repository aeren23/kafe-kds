# REST API Referansı — Kafe KDS

Bu belge, **Kafe KDS REST API**'nin tüm **30 yol / 39 operasyonunu**, ortak kurallarını, hata kodlarını ve CSV dışa aktarım şemalarını listeler.

---

## 1. Genel Kurallar

- **Base URL:** `http://localhost:8000`
- **Etkileşimli Swagger UI:** `http://localhost:8000/docs`
- **OpenAPI 3.1 JSON Şeması:** [`docs/openapi.json`](openapi.json)
- **Format:** JSON (`snake_case`), karakter kodlaması UTF-8.
- **Tarih / Saat:** ISO-8601 (`YYYY-MM-DD` / `YYYY-MM-DDTHH:MM:SS`).
- **Oranlar:** Ondalık olarak gönderilir ve döner (`0.20` = %20, `0.60` = %60).
- **Yuvarlama:** Para ve miktarlar `2`, oranlar `4`, birim fiyatlar `6` ondalık basamak.
- **CORS:** Varsayılan izinli kaynaklar `http://localhost:5173` ve `http://localhost:3000`.
- **Metin alanları:** `code`, `name` ve `product_code` alanları baştan/sondan kırpılır (`strip`); yalnızca boşluk içeren değerler `422 VALIDATION` ile reddedilir.

---

## 2. Birleşik Hata Formatı

Tüm `4xx` / `422` yanıtları aşağıdaki zarfı kullanır:

```json
{
  "detail": {
    "code": "INSUFFICIENT_STOCK",
    "message": "Yetersiz stok nedeniyle satış kaydedilemedi; işlem geri alındı.",
    "items": [
      {
        "ingredient_code": "H20",
        "ingredient_name": "Tost Ekmeği",
        "required": 83.33,
        "available": 15.0
      }
    ]
  }
}
```

| HTTP | `detail.code` | Açıklama |
|---|---|---|
| `403` | `FORBIDDEN` | Admin uç noktası devre dışı (`ALLOW_ADMIN=false`). |
| `404` | `NOT_FOUND` | İstenen kayıt bulunamadı. |
| `409` | `DUPLICATE_CODE` | Tekil `code` alanı zaten kullanımda. |
| `409` | `INSUFFICIENT_STOCK` | Satış veya fire için yeterli stok yok; işlem geri alındı (`items` içinde eksikler listelenir). |
| `409` | `INVALID_STATE` | Geçersiz durum geçişi veya ilişkili kaydı olan ham madde/ürün silme denemesi. |
| `422` | `PRODUCT_HAS_NO_RECIPE` | Reçetesi tanımlanmamış ürün satılmaya çalışıldı. |
| `422` | `VALIDATION` | İstek gövdesi, sorgu parametresi veya ayar aralığı doğrulama hatası. |

---

## 3. Uç Noktalar

### 3.1. Sağlık ve Ayarlar

| Yöntem | Yol | Açıklama |
|---|---|---|
| `GET` | `/health` | API ve veritabanı bağlantı kontrolü (`{"status":"ok","database":"ok"}`). |
| `GET` | `/settings` | Etkin model parametrelerini döner (`service_level`, `z`, `holding_rate`, `critical_margin`, `abc_a`, `abc_b`, `days_per_year`, `vat_rate`, `cv`, `review_period_days`, `ma_min_days`, `ma_max_days`, `order_policy`). |
| `PUT` | `/settings` | Model parametrelerini günceller; çapraz alan doğrulaması yapar (`abc_a < abc_b <= 1`, `ma_min_days <= ma_max_days`, aralık kontrolleri). |

### 3.2. Ham Maddeler ve Fiyat Geçmişi (G1, G4)

| Yöntem | Yol | Parametre / Not |
|---|---|---|
| `GET` | `/ingredients` | `?active_only=false` — Koda göre sıralı ham madde listesi. |
| `POST` | `/ingredients` | Yeni ham madde oluşturur (`201 Created`). Tekrarlayan kodda `409 DUPLICATE_CODE`. |
| `GET` | `/ingredients/price-history` | `?limit=100` (`1..1000`) — Tüm ham maddelerdeki son fiyat değişiklikleri (`ingredient_code`, `ingredient_name` dahil). |
| `GET` | `/ingredients/{ingredient_id}` | Tek ham madde detayı (`404 NOT_FOUND`). |
| `PUT` | `/ingredients/{ingredient_id}` | Günceller. Fiyat/paket değişirse `price_history` yazar; etkilenen tüm ürünlerin eski/yeni maliyet ve marjlarını `affected_products` dizisinde döner. |
| `DELETE` | `/ingredients/{ingredient_id}` | İlişkili reçete/stok/hareket/öneri/eksik talep yoksa siler (`204`), varsa `409 INVALID_STATE` döner. |
| `GET` | `/ingredients/{ingredient_id}/price-history` | Belirli bir ham maddenin fiyat değişim geçmişi. |

### 3.3. Ürünler, Reçete ve Maliyetler (G2, G3, G5)

| Yöntem | Yol | Parametre / Not |
|---|---|---|
| `GET` | `/products` | `?active_only=false` — Menü ürünleri listesi. |
| `POST` | `/products` | Yeni menü ürünü oluşturur (`201 Created`). |
| `GET` | `/products/costs` | `?threshold=` (`0 <= x < 1`, verilmezse `settings.critical_margin`) — Tüm ürünlerin anlık maliyeti, net fiyatı, marjı ve `below_threshold` bayrağı (reçetesiz ürünlerde `false`). |
| `POST` | `/products/recipe-preview` | `{menu_price, items}` — Kaydetmeden brüt miktar, maliyet ve marj önizlemesi. |
| `GET` | `/products/{product_id}` | Tek ürün detayı. |
| `PUT` | `/products/{product_id}` | Ürün alanlarını günceller. |
| `DELETE` | `/products/{product_id}` | Satış geçmişi yoksa siler ve reçetesini temizler (`204`); satılmışsa `409 INVALID_STATE`. |
| `GET` | `/products/{product_id}/recipe` | Ürün reçete satırları, brüt miktarlar, satır maliyetleri ve toplam marj. |
| `PUT` | `/products/{product_id}/recipe` | Reçeteyi atomik olarak değiştirir ve güncel maliyet/marj özetini döner. Aynı ham madde iki kez gönderilirse `422`. |

### 3.4. Satışlar (G6, G9)

| Yöntem | Yol | Parametre / Not |
|---|---|---|
| `POST` | `/sales` | `{sold_at?, items: [{product_id? \| product_code?, quantity}]}` — Tek işlemde FIFO stok düşümü yapar, `ROP` altına inerse `PENDING` öneri üretir (`201`). Yetersiz stokta `409 INSUFFICIENT_STOCK`, pasif/reçetesiz üründe `422`. |
| `GET` | `/sales` | `?from=YYYY-MM-DD&to=YYYY-MM-DD&limit=200` — Satış listesi ve kalem detayları. |
| `GET` | `/sales/{sale_id}` | Tek satış detayı (`404 NOT_FOUND`). |

### 3.5. Stok Yönetimi (G7, G8, G9)

| Yöntem | Yol | Parametre / Not |
|---|---|---|
| `POST` | `/stock/receipts` | `{ingredient_id, quantity, received_date?, unit_price?, purchase_suggestion_id?, note?}` — Yeni parti açar (`201`). Eşleşen `APPROVED` öneriyi otomatik `RECEIVED` yapar; yanlış ham madde veya `PENDING`/`REJECTED` öneri verilirse `409 INVALID_STATE`. İleri tarihli mal kabul mevcut partileri erken SKT'ye düşürmez. |
| `POST` | `/stock/adjustments` | `{ingredient_id, type: "WASTE"\|"COUNT", quantity?, counted_quantity?, note?}` — Fire düşümü veya sayım düzeltmesi (`201`). Oluşan yeni sipariş önerilerini `new_suggestions` içinde döner. |
| `POST` | `/stock/expire` | `{as_of?}` — Son kullanma tarihi dolmuş partileri manuel olarak `SPOILAGE` hareketiyle sıfırlar ve gerekirse öneri üretir. |
| `GET` | `/stock/status` | `?as_of=&status=CRITICAL\|REORDER\|OK&sort_by=code\|coverage_days\|status&active_only=false` — Canlı stok, `on_order`, `ip`, `d_bar`, `d_bar_source`, `sigma`, `ss`, `rop`, `eoq`, `eoq_capped`, `capped`, `coverage_days`, `status`, `nearest_expiry`, `active`. |
| `GET` | `/stock/lots` | `?ingredient_id=&only_active=false` — SKT sırasına göre stok partileri (`only_active=true` ile yalnızca kalan miktarı `> 0` olanlar). |
| `GET` | `/stock/movements` | `?ingredient_id=&type=SALE\|RECEIPT\|WASTE\|COUNT_ADJUSTMENT\|SPOILAGE&limit=200` — Stok hareket geçmişi. |
| `GET` | `/stock/unmet-demands` | `?ingredient_id=&limit=200` — Esnek CSV içe aktarımında kaydedilen karşılanamayan talep kayıtları. |

### 3.6. Sipariş Önerileri (G9, G10)

| Yöntem | Yol | Parametre / Not |
|---|---|---|
| `GET` | `/purchase-suggestions` | `?status=PENDING\|APPROVED\|RECEIVED\|REJECTED` — Sipariş önerileri listesi. |
| `POST` | `/purchase-suggestions/evaluate` | Tüm aktif ham maddeleri değerlendirir ve `IP <= ROP` olan (açık önerisi bulunmayan) kalemler için `PENDING` öneri üretir. |
| `GET` | `/purchase-suggestions/{suggestion_id}` | Tek öneri detayı. |
| `POST` | `/purchase-suggestions/{suggestion_id}/decision` | `{decision: "approve"\|"reject", quantity?}` — Yalnızca `PENDING` önerileri karara bağlar (`409 INVALID_STATE` çift karar koruması). |

### 3.7. Gösterge Paneli (G11)

| Yöntem | Yol | Parametre / Not |
|---|---|---|
| `GET` | `/dashboard` | `?threshold=&as_of=` — `counts.{critical,reorder,pending_suggestions,margin_warnings,today_sales_units,today_revenue}`, `critical_stocks`, `reorder_stocks`, `stock_alerts` (`coverage_days` sıralı), `pending_suggestions`, `margin_warnings`, `expiring_lots` (2 gün içinde dolacaklar). |

### 3.8. ABC Analizi ve Zam Senaryosu (G13, G14)

| Yöntem | Yol | Parametre / Not |
|---|---|---|
| `GET` | `/analysis/abc` | Yıllık kullanım değerine göre A/B/C sınıflandırması, özet sayılar ve Pareto grafiği için hazır `pareto` dizisi. |
| `POST` | `/scenarios/price-increase` | `{changes: [{ingredient_id, rate}], threshold?, only_affected?}` — **Salt okunur** (`read_only: true`) senaryo simülasyonu. Veritabanına yazmaz; her üründe `active`, `current_cost`, `new_cost`, `current_margin`, `new_margin`, `change_pp`, `below_threshold` ve başabaş zam oranı `breakeven_increases` döner. |

### 3.9. Veri İçe / Dışa Aktarım (G12)

| Yöntem | Yol | Parametre / Not |
|---|---|---|
| `POST` | `/data/import/sales` | `multipart/form-data` (`file`) — Zorunlu CSV sütunları: `date, product_code, quantity`. Esnek modda çalışır; stok yetersizse `unmet_demands` kaydı oluşturur. |
| `GET` | `/data/export/{dataset}` | İndirilebilir UTF-8 BOM (`utf-8-sig`) CSV döndürür. Geçersiz isimde `422 VALIDATION`. |

#### Desteklenen 8 Dışa Aktarım Veri Kümesi

| `dataset` | Dosya Adı | Sütunlar |
|---|---|---|
| `stock-status` | `stock_status.csv` | `code, name, unit, on_hand, on_order, ip, d_bar, d_bar_source, sigma, ss, rop, eoq, eoq_capped, capped, coverage_days, status, nearest_expiry` |
| `product-costs` | `product_costs.csv` | `code, name, menu_price, net_price, cost, margin, below_threshold, has_recipe, active` |
| `abc` | `abc_analysis.csv` | `rank, code, name, unit, d_bar, annual_demand, unit_price, annual_value, share, previous_cumulative_share, cumulative_share, abc_class` |
| `movements` | `stock_movements.csv` | `id, ingredient_code, ingredient_name, lot_id, sale_id, type, quantity, occurred_at, note` |
| `sales` | `sales.csv` | `sale_id, sold_at, source, product_code, product_name, quantity, unit_price, unit_cost, sale_total` |
| `suggestions` | `purchase_suggestions.csv` | `id, ingredient_code, ingredient_name, quantity, status, reason, rop_at_creation, ip_at_creation, created_at, decided_at, expected_delivery, received_at` |
| `unmet-demands` | `unmet_demands.csv` | `id, sale_id, ingredient_code, ingredient_name, unit, quantity, occurred_at` |
| `price-history` | `price_history.csv` | `id, ingredient_code, ingredient_name, old_package_price, new_package_price, old_package_size, new_package_size, old_unit_price, new_unit_price, changed_at` |

### 3.10. Yönetim (Geliştirme / Demo)

| Yöntem | Yol | Parametre / Not |
|---|---|---|
| `POST` | `/admin/seed` | `{reset: true, seed_date?: "YYYY-MM-DD"}` — `ALLOW_ADMIN=true` iken tez referans veri kümesini (24 ham madde, 15 ürün, 65 reçete satırı) yükler veya sıfırlar. Kapalıysa `403 FORBIDDEN`. |

---

## 4. Örnek `curl` Komutları

```bash
# 1. Sağlık kontrolü
curl "http://localhost:8000/health"

# 2. Gösterge paneli
curl "http://localhost:8000/dashboard"

# 3. Kritik stokları kapsama gününe göre sırala
curl "http://localhost:8000/stock/status?status=CRITICAL&sort_by=coverage_days"

# 4. Ürün maliyetleri (özel marj eşiği %80)
curl "http://localhost:8000/products/costs?threshold=0.80"

# 5. Satış kaydı (3 Latte — tek işlemde FIFO düşümü ve öneri kontrolü)
curl -X POST http://localhost:8000/sales \
  -H "Content-Type: application/json" \
  -d '{"items": [{"product_code": "U01", "quantity": 3}]}'

# 6. Salt okunur zam senaryosu (Süt +%20)
curl -X POST http://localhost:8000/scenarios/price-increase \
  -H "Content-Type: application/json" \
  -d '{"changes": [{"ingredient_id": 1, "rate": 0.20}], "threshold": 0.75, "only_affected": true}'

# 7. ABC analizi ve Pareto serisi
curl "http://localhost:8000/analysis/abc"

# 8. CSV satış içe aktarımı (esnek mod)
curl -X POST http://localhost:8000/data/import/sales \
  -F "file=@sales.csv"

# 9. CSV dışa aktarımı
curl -OJ "http://localhost:8000/data/export/stock-status"
```
