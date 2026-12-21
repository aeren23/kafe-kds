# Kafe KDS — Web Arayüzü (Kişi 3)

Kafe KDS backend API'sine bağlanan React tek sayfalık uygulama. Tezdeki 9 ekranın (FRONTEND_HANDOFF §3) tamamını, gereksinim G1–G14 ile birlikte karşılar.

**Teknoloji:** React 19 · TypeScript (strict) · Vite 6 · React Router 7 · TanStack Query 5 · Recharts (Pareto grafiği) · Vitest · Fontsource (Fraunces, Work Sans).
API tipleri `../docs/openapi.json` dosyasından otomatik üretilir (`src/api/schema.d.ts`); backend sözleşmesi değişirse `npm run gen:api` çalıştırın.

## Çalıştırma

### Geliştirme (Vite)

```bash
# 1) Backend (proje kökünde)
docker compose up -d --build db api

# 2) Arayüz
cd frontend
npm install
npm run dev          # http://localhost:5173
```

API adresi varsayılan olarak `http://localhost:8000`'dir; farklıysa `.env.example` dosyasını `.env.local` olarak kopyalayıp `VITE_API_URL` değerini değiştirin.

> Tarayıcıda **`localhost`** adresini kullanın (`127.0.0.1` değil): backend CORS yalnızca `http://localhost:5173` ve `http://localhost:3000` kaynaklarına izin verir.

### Docker Compose ile tümü

```bash
docker compose up -d --build   # DB + API (8000) + arayüz (3000)
```

Arayüz `http://localhost:3000` adresinde nginx üzerinden sunulur.

### Komutlar

| Komut | Açıklama |
|---|---|
| `npm run dev` | Geliştirme sunucusu (5173) |
| `npm run build` | Tip kontrolü + üretim derlemesi (`dist/`) |
| `npm run preview` | Derlenmiş sürümü 3000 portunda önizleme |
| `npm test` | Birim testleri (Vitest + Testing Library) |
| `npm run typecheck` | Yalnızca TypeScript kontrolü |
| `npm run gen:api` | `docs/openapi.json` → `src/api/schema.d.ts` |

## Ekranlar

| # | Ekran | Yol | Rol | Gereksinim | Kullanılan uç noktalar |
|---|---|---|---|---|---|
| 1 | Gösterge Paneli | `/` | Yönetici | G11 | `GET /dashboard`, `POST /purchase-suggestions/{id}/decision` |
| 2 | Satış Girişi | `/satis` | Yönetici, Kasiyer | G6, G9 | `GET /products`, `POST /sales`, `GET /sales` |
| 3 | Stok | `/stok` | Yönetici, Kasiyer | G7, G8 | `GET /stock/status`, `/stock/lots`, `/stock/movements`, `/stock/unmet-demands`, `POST /stock/receipts`, `/stock/adjustments`, `/stock/expire` |
| 4 | Sipariş Önerileri | `/siparis-onerileri` | Yönetici | G9, G10 | `GET /purchase-suggestions`, `POST /purchase-suggestions/evaluate`, `POST …/{id}/decision`, `POST /stock/receipts` (teslim al) |
| 5 | Ham Maddeler | `/ham-maddeler` | Yönetici | G1, G4 | `GET/POST /ingredients`, `PUT/DELETE /ingredients/{id}`, `GET /ingredients/price-history` |
| 6 | Ürünler & Reçete | `/urunler/:id` | Yönetici | G2, G3 | `GET/POST /products`, `PUT/DELETE /products/{id}`, `GET/PUT /products/{id}/recipe`, `POST /products/recipe-preview` |
| 7 | Maliyet & Marj | `/maliyet` | Yönetici | G3, G5 | `GET /products/costs?threshold=` |
| 8 | ABC & Zam Senaryosu | `/analiz` | Yönetici | G13, G14 | `GET /analysis/abc`, `POST /scenarios/price-increase` |
| 9 | Veri & Ayarlar | `/veri-ayarlar` | Yönetici | G12 | `POST /data/import/sales`, `GET /data/export/{dataset}`, `GET/PUT /settings`, `POST /admin/seed` |

**Roller:** Yetkilendirme kapsam dışında olduğundan (tez Alt bölüm 1.6) roller sol alttaki “Yönetici / Kasiyer” anahtarıyla ayrı menüler olarak gösterilir. Kasiyer yalnızca Satış Girişi ve Stok (mal kabul, fire/sayım) ekranlarını görür.

## Tasarım kararları

- **Görünüm (“Kavrulmuş”):** espresso kahvesi yan menü, krem zemin, kiremit rengi düğmeler; başlıklarda Fraunces, metinde Work Sans. Yazı tipleri paketle gelir (`@fontsource`), internet bağlantısı gerektirmez. Logo ve gösterge panelindeki latte art'lı fincan `src/components/LatteArt.tsx` içinde SVG olarak çizilmiştir.

- **Hata zarfı:** Tüm `4xx/422` yanıtları `ApiError`'a çevrilir (`src/api/client.ts`). `INSUFFICIENT_STOCK` eksik ham maddeleri tablo olarak gösterir; `INVALID_STATE` (silinemeyen kayıt) için “Pasife al” önerilir; `DUPLICATE_CODE` ilgili form alanının altında gösterilir.
- **Erişilebilirlik:** Durumlar yalnızca renkle değil, metin ve simgeyle de verilir (⚠ Kritik, ● Sipariş ver, ✓ Yeterli) — tez Alt bölüm 2.7, Nielsen ilkeleri.
- **Biçimlendirme:** Türkçe yerel ayar (`39,80 TL`, `%78,11`, `22.881 ml`). Oranlar API'ye ondalık (`0.20`), kullanıcıya yüzde olarak gösterilir; girişlerde ondalık virgül kabul edilir.
- **Reçete önizleme:** Reçete düzenlenirken 300 ms gecikmeli `recipe-preview` çağrısıyla brüt miktar, maliyet ve marj kaydetmeden önce güncellenir.
- **Fiyat değişikliği:** `PUT /ingredients/{id}` yanıtındaki `affected_products` listesi, eski/yeni maliyet ve marj farkıyla banner olarak gösterilir.

## Klasör yapısı

```
src/
  api/          client.ts (fetch + hata zarfı), endpoints.ts (tipli API), schema.d.ts (üretilmiş)
  components/   ui.tsx (Card, Badge, Modal…), DataTable.tsx (sıralanabilir tablo), Toast.tsx
  lib/          format.ts (TR biçimlendirme), role.tsx (Yönetici/Kasiyer)
  pages/        9 ekran
  __tests__/    birim testleri
```
