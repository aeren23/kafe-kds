# Geliştirme İlerleme Kaydı (Checkpoint)

**Son güncelleme:** 2026-12-14  
**Repo yolu:** `C:\Users\alihe\projects\kafe-kds`  
**Durum:** Faz 2 tamamlandı, tüm testler hem SQLite hem PostgreSQL üzerinde geçti ve temiz noktada duraklatıldı.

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
   - Faz 1 uç noktaları (`/ingredients`, `/products`, `/products/{id}/recipe`, `/products/recipe-preview`, `/products/costs`, `/settings`, `/health`, `/admin/seed`) yazıldı ve doğrulandı.

4. **Adım 3 — Faz 2 API (G6–G12)** *(bu checkpoint commit'i)*
   - Servisler: `demand.py` (ilk 14 gün planlanan, sonrası 14–28 gün hareketli ortalama), `stock.py` (parti/FIFO, otomatik + manuel SKT `SPOILAGE`, mal kabul, `WASTE`/`COUNT` düzeltme), `suggestions.py` (tek açık öneri kısıtı, `PENDING -> APPROVED -> RECEIVED | REJECTED`), `sales.py` (tek transaction + 409 `INSUFFICIENT_STOCK` rollback), `dashboard.py`, `imports.py` (lenient CSV + `UnmetDemand`), `exports.py` (6 veri kümesi CSV), `analysis.py` (ABC ve senaryo servis katmanı şimdiden hazır).
   - Uç noktalar: `/sales`, `/stock/{receipts,adjustments,expire,status,lots,movements}`, `/purchase-suggestions`, `/dashboard`, `/data/import/sales`, `/data/export/{dataset}`.
   - **Doğrulama:** `ruff check src tests` temiz; `pytest` **35/35** hem SQLite hem PostgreSQL (`kds_test`) üzerinde geçti; `docs/openapi.json` güncellendi.

---

## Kalan Adımlar (3 Adım)

1. **Adım 4 — Faz 3 API (G13–G14)**
   - `GET /analysis/abc` ve `POST /scenarios/price-increase` router ve Pydantic şemaları (`services/analysis.py` hazır, sadece API katmanı ve testler eklenecek).
   - CLI `kds report scenarios` komutu (zam oranları `{0.10, 0.20, 0.30, 0.50}` × eşikler `{0.60, 0.75, 0.80}` CSV çıktısı).
   - Faz 3 entegrasyon ve performans (< 2 s, 100 ürün) testleri + `docs/openapi.json` güncellemesi.

2. **Adım 5 — Simülasyon Motoru ve İstatistiksel Analiz (`kds/sim`)**
   - Önce `docs/simulation_assumptions.md` (A1–A8, Elif onayı için) ve `docs/analysis_plan.md` yazılıp commit edilecek.
   - 30 tekrarlı Poisson sentetik talep üreteci (`kds sim generate`), P1/P2/P3 günlük simülasyon motoru (`kds sim run`), duyarlılık analizleri ve Wilcoxon + %95 bootstrap analizi (`kds sim analyze`).
   - Simülasyon birim testleri ve `docs/results_preview.md` çıktısı.

3. **Adım 6 — Bitiriş ve Son Doğrulamalar**
   - Kurulum, test, simülasyon ve Evla (frontend) için kullanım rehberi içeren Türkçe `README.md`.
   - Son `ruff check`, SQLite + PostgreSQL tam test koşusu ve `uvicorn` ile canlı `/health`, `/products/costs` uçtan uca doğrulaması.
