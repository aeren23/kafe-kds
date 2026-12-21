# Geliştirme İlerleme Kaydı

**Son güncelleme:** 2026-12-21  
**Repo yolu:** `C:\Users\alihe\projects\kafe-kds`  
**Durum:** Tüm backend geliştirme, simülasyon, istatistiksel analiz, API denetimi ve frontend teslim dokümantasyonu tamamlandı ve doğrulandı.

---

## Tamamlanan Adımlar

1. **Adım 0 — İskelet ve Örnek Veri Kümesi** (`3dba1f8`)
   - `uv` + Python 3.12 ortamı kuruldu, monorepo (`backend/`, `frontend/`, `docs/`) oluşturuldu.
   - Excel'den 24 ham madde, 15 ürün, 65 reçete satırı, `parameters.json` ve `golden_*.csv` test referansları üretildi.
   - `docs/PLAN.md`, `docs/naming_map.md`, `docs/er_changes.md` yazıldı.

2. **Adım 1 — Çekirdek Matematiksel Formüller** (`9e2c566`)
   - `kds/core/{formulas,abc,scenario,policies}.py` veritabanından bağımsız saf Python olarak yazıldı.
   - Ek A elle çözülmüş örnekler ve tüm 24 ham madde / 15 ürün golden değerleri doğrulandı (21/21 birim testi).

3. **Adım 2 — Veritabanı ve Faz 1 API (G1–G5)** (`4ec94a9`)
   - Tüm ORM modelleri (`kds/db/models.py`), Alembic ilk migration (`ff82dd4737ba`) ve CLI (`kds seed`, `kds export-openapi`) tamamlandı.
   - PostgreSQL 17.6 konteyneri (`kafe-kds-db-1`, host port `5433`, veritabanları `kds` ve `kds_test`) başlatıldı ve migration uygulandı.
   - Faz 1 uç noktaları (`/ingredients`, `/products`, `/products/{id}/recipe`, `/products/recipe-preview`, `/products/costs`, `/settings`, `/health`, `/admin/seed`) doğrulandı.

4. **Adım 3 — Faz 2 API (G6–G12)** (`0becce8`)
   - `demand.py`, `stock.py`, `suggestions.py`, `sales.py`, `dashboard.py`, `imports.py`, `exports.py` ve uç noktaları (`/sales`, `/stock/*`, `/purchase-suggestions/*`, `/dashboard`, `/data/*`) tamamlandı.

5. **Adım 4 — Faz 3 API (G13–G14) ve Rapor CLI** (`c34017d`)
   - `GET /analysis/abc` ve salt okunur `POST /scenarios/price-increase` uç noktaları eklendi.
   - `kds report scenarios` CLI komutu ve Faz 3 entegrasyon/performans testleri eklendi; `docs/openapi.json` güncellendi.

6. **Adım 5 — Simülasyon ve İstatistiksel Analiz (`kds/sim`)** (`a495970`, `07c551a`)
   - Ön kayıtlı `docs/simulation_assumptions.md` (A1–A8) ve `docs/analysis_plan.md` simülasyon çalıştırılmadan önce commit edildi.
   - 30 tekrarlı sentetik Poisson talep üretici, günlük FIFO/SKT simülatörü (`P1`, `P2`, `P3`), 12 duyarlılık senaryosu, Wilcoxon işaretli sıralar testi ve %95 percentile bootstrap analizi tamamlandı; ön bulgular `docs/results_preview.md` dosyasına kaydedildi.

7. **Adım 6 — Dokümantasyon ve İlk Docker Doğrulaması** (`2c17386`)
   - Türkçe `README.md` tamamlandı.
   - `ruff check`, SQLite ve PostgreSQL üzerinde tüm 45 test ve canlı Docker `/health` + `/dashboard` uçtan uca kontrolü doğrulandı.

8. **Adım 7 — API Denetimi, Eksik Uç Noktalar ve Frontend Teslimi** (`6b94ce3` + son inceleme)
   - `GET /stock/movements?type=...`, `GET /purchase-suggestions?status=...`, `GET /stock/status?status=...&sort_by=...` için `Literal` + `422 VALIDATION`, `PUT /settings` çapraz alan doğrulaması, ileri tarihli parti izolasyonu (`received_date <= as_of`), reçetesiz ürün `below_threshold` düzeltmesi ve `code`/`name`/`product_code` boşluk temizleme eklendi.
   - Yeni uç noktalar/alanlar: `DELETE /ingredients/{id}`, `DELETE /products/{id}`, `GET /ingredients/price-history`, `GET /sales/{id}`, `GET /purchase-suggestions/{id}`, `GET /stock/unmet-demands`, `stock/status` filtre/sıralama ve `active`, `stock/lots?only_active=true`, `adjustments` içinde `new_suggestions`, `dashboard` içinde `reorder_stocks`/`stock_alerts`/`today_*`, `export` için `unmet-demands` ve `price-history` (toplam 8), `ScenarioProductOut.active`.
   - Son inceleme düzeltmeleri: `kds report scenarios --source db` 4'lü tuple açılımı, ileri tarihli mal kabulün bugünkü kısa ömürlü partileri erken SKT'ye düşürmemesi, `estimate_daily_demands(..., as_of=...)` tarih sınırı ve reçetesiz ürün senaryo marj kontrolü.
   - `docs/FRONTEND_HANDOFF.md`, güncel `docs/openapi.json`, `docs/naming_map.md`, `frontend/README.md` ve `backend/tests/integration/test_api_audit.py` eklendi.

9. **Adım 8 — Web Arayüzü (Kişi 3 — Evla)**
   - `frontend/` altında React 19 + TypeScript + Vite tek sayfalık uygulama; FRONTEND_HANDOFF'taki 9 ekranın tamamı (Gösterge Paneli, Satış Girişi, Stok, Sipariş Önerileri, Ham Maddeler, Ürünler & Reçete, Maliyet & Marj, ABC & Zam Senaryosu, Veri & Ayarlar).
   - API tipleri `docs/openapi.json`'dan üretildi (`npm run gen:api`); birleşik hata zarfı (`INSUFFICIENT_STOCK`, `INVALID_STATE`, `DUPLICATE_CODE`, `FORBIDDEN`) için ekran içi aksiyonlar eklendi.
   - Yönetici / Kasiyer rol menüleri (yetkilendirmesiz), reçete önizleme, fiyat değişikliğinde etkilenen ürünler banner'ı, Pareto grafiği, salt okunur zam senaryosu, CSV içe/dışa aktarım ve ayar formu.
   - `docker-compose.yml`'e `web` servisi (nginx, port `3000`) eklendi.
   - 12 birim testi (Vitest) ve SQLite üzerinde çalışan API'ye karşı uçtan uca kontrol: 3 latte satışında 765,31 ml süt düşümü, yetersiz stokta geri alma, öneri onay → teslim al akışı, süte %20 zamda 6 ürünün maliyet farkı.

