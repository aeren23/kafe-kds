# Frontend Teslim Rehberi (Evla İçin — Kafe KDS API)

Bu belge, React arayüzünü geliştirirken `Kafe KDS` backend API'sine hızlıca bağlanman için tek sayfalık referanstır.

## 1. API'yi Ayağa Kaldırma

Proje kök klasöründe:

```powershell
docker compose up -d --build
```

- **Base URL:** `http://localhost:8000`
- **Etkileşimli Swagger UI:** `http://localhost:8000/docs`
- **OpenAPI JSON Sözleşmesi:** [`docs/openapi.json`](openapi.json) *(TypeScript tip üretimi için `openapi-typescript` ile doğrudan kullanılabilir)*
- **Sağlık Kontrolü:** `GET /health` → `{"status":"ok","database":"ok"}`
- **CORS:** `http://localhost:5173` (Vite) ve `http://localhost:3000` (CRA/Next) varsayılan olarak etkindir.

### Demo / Test Verisini Sıfırlama

Kısa raf ömürlü ürünler (`H15` krema 3 gün, `H20` tost ekmeği 5 gün) zamanla SKT nedeniyle otomatik fireye düşer. Geliştirme veya sunum öncesi veritabanını bugünün tarihiyle sıfırlamak için:

```bash
curl -X POST http://localhost:8000/admin/seed \
  -H "Content-Type: application/json" \
  -d '{"reset": true}'
```

> Prod ortamında `ALLOW_ADMIN=false` verildiğinde bu uç nokta `403 FORBIDDEN` döner.

---

## 2. Veri Sözleşmesi & Yuvarlama

- **Kimlikler & alan adları:** İngilizce (`camel` değil `snake_case`). İçerik ve hata mesajları Türkçedir.
- **Oranlar:** `0.20` = %20, `0.60` = %60, `0.7811` = %78,11.
- **Yuvarlama:** Para ve miktarlar `2`, oranlar `4`, birim fiyatlar `6` ondalık basamakla döner.
- **Tarih/Saat:** ISO-8601 (`YYYY-MM-DD` / `YYYY-MM-DDTHH:MM:SS`).

---

## 3. Ekran → API Eşleme Tablosu (9 Ekran)

| # | Ekran | Kullanılacak Uç Noktalar | Notlar |
|---|---|---|---|
| 1 | **Gösterge Paneli** | `GET /dashboard?threshold=&as_of=` | `counts.{critical,reorder,pending_suggestions,margin_warnings,today_sales_units,today_revenue}`, `critical_stocks`, `reorder_stocks`, `stock_alerts` (`coverage_days` sıralı), `pending_suggestions`, `margin_warnings`, `expiring_lots` |
| 2 | **Ham Maddeler** | `GET /ingredients?active_only=`, `POST /ingredients`, `GET/PUT/DELETE /ingredients/{id}`, `GET /ingredients/price-history`, `GET /ingredients/{id}/price-history` | `PUT` fiyat/paket/fire değişince `affected_products` listesini döner. Kullanımda olan ham madde `DELETE` edilemez (`409 INVALID_STATE` → kullanıcıya `active=false` öner). |
| 3 | **Ürünler & Reçete** | `GET /products?active_only=`, `POST /products`, `GET/PUT/DELETE /products/{id}`, `GET/PUT /products/{id}/recipe`, `POST /products/recipe-preview` | `recipe-preview` kaydetmeden brüt miktar/maliyet/marj önizler. Satılmış ürün `DELETE` edilemez (`409 INVALID_STATE` → `active=false`). |
| 4 | **Maliyet & Marj** | `GET /products/costs?threshold=` | Eşik verilmezse `settings.critical_margin` (`0.60`) kullanılır. Reçetesiz ürünlerde `has_recipe=false`, `below_threshold=false` döner. |
| 5 | **Satış Girişi** | `POST /sales`, `GET /sales?from=&to=&limit=`, `GET /sales/{id}` | Aynı üründen birden fazla satır gönderilebilir; stok yetersizse tüm işlem geri alınır (`409 INSUFFICIENT_STOCK`). Yanıt: `deductions`, `new_suggestions`, `warnings`. |
| 6 | **Stok Durumu & Hareketler** | `GET /stock/status?status=&sort_by=&active_only=&as_of=`, `GET /stock/lots?ingredient_id=&only_active=`, `GET /stock/movements?ingredient_id=&type=&limit=`, `GET /stock/unmet-demands?ingredient_id=&limit=`, `POST /stock/receipts`, `POST /stock/adjustments`, `POST /stock/expire` | `status`: `CRITICAL\|REORDER\|OK`, `sort_by`: `code\|coverage_days\|status`. `adjustments` (`WASTE`/`COUNT`) yanıtında oluşan `new_suggestions` listesi döner. `receipts` eşleşen `APPROVED` öneriyi otomatik `RECEIVED` yapar. |
| 7 | **Sipariş Önerileri** | `GET /purchase-suggestions?status=`, `GET /purchase-suggestions/{id}`, `POST /purchase-suggestions/evaluate`, `POST /purchase-suggestions/{id}/decision` | Yaşam döngüsü: `PENDING → APPROVED → RECEIVED` veya `REJECTED`. Karar gövdesi: `{"decision":"approve","quantity":...}` veya `{"decision":"reject"}`. |
| 8 | **ABC Analizi & Zam Senaryosu** | `GET /analysis/abc`, `POST /scenarios/price-increase` | ABC yanıtında Pareto grafiği için hazır `pareto` dizisi var. Zam senaryosu **salt okunurdur** (`read_only: true`), DB'yi değiştirmez; her üründe `active` ve başabaş zam oranı `breakeven_increases` döner. |
| 9 | **Veri İçe/Dışa Aktarım & Ayarlar** | `POST /data/import/sales`, `GET /data/export/{dataset}`, `GET/PUT /settings` | CSV içe aktarım `multipart/form-data` (`file`) alır ve esnek modda çalışıp eksikleri `unmet_demands`'e yazar. 8 export veri kümesi: `stock-status`, `product-costs`, `abc`, `movements`, `sales`, `suggestions`, `unmet-demands`, `price-history`. |

---

## 4. Standart Hata Zarfı ve Önerilen UI Aksiyonları

Tüm `4xx`/`422` yanıtları aynı yapıyı kullanır:

```json
{
  "detail": {
    "code": "INSUFFICIENT_STOCK",
    "message": "Yetersiz stok nedeniyle satış kaydedilemedi; işlem geri alındı.",
    "items": [
      {"ingredient_code": "H20", "ingredient_name": "Tost Ekmeği", "required": 83.33, "available": 15.0}
    ]
  }
}
```

| HTTP | `detail.code` | Önerilen Frontend Aksiyonu |
|---|---|---|
| `404` | `NOT_FOUND` | Kayıt bulunamadı uyarısı göster, listeyi yenile. |
| `409` | `DUPLICATE_CODE` | İlgili form alanının (`code`) altında "Bu kod zaten kullanılıyor" mesajı göster. |
| `409` | `INSUFFICIENT_STOCK` | `detail.items` dizisindeki eksik ham maddeleri (`ingredient_name`, `required`, `available`) modal/tablo olarak göster. |
| `409` | `INVALID_STATE` | Geçersiz işlem uyarısı göster (ör. silinemeyen kayıt için "Pasife Al" öner, zaten karar verilmiş öneri için listeyi yenile). |
| `422` | `PRODUCT_HAS_NO_RECIPE` | Kullanıcıyı ilgili ürünün reçete ekranına (`/products/{id}/recipe`) yönlendir. |
| `422` | `VALIDATION` | `detail.message` veya `detail.items[].loc` bilgisini form doğrulama hatası olarak göster. |
| `403` | `FORBIDDEN` | Admin uç noktasının kapalı olduğunu bildir. |

---

## 5. Faydalı İpuçları

- Bir `PUT /ingredients/{id}` sonrası ekranda `affected_products` boş değilse anlık marj değişimi özet banner'ı göstermek jüri/demo açısından çok etkilidir.
- `GET /stock/status?sort_by=coverage_days` çıktısında `coverage_days: null` (tüketimi 0 olan ham madde) her zaman en sona atılır.
- Türkçe karakterli Excel açılışı için CSV çıktıları UTF-8 BOM (`utf-8-sig`) ile döner.
