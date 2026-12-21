# Kafe KDS — Dinamik Reçete, Stok ve Maliyet Yönetimi Karar Destek Sistemi

Pamukkale Üniversitesi Mühendislik Fakültesi Lisans Bitirme Tezi kapsamında geliştirilen, tek şubeli bir kafe işletmesi için reçete (BOM) tabanlı stok düşümü, ROP/EOQ sipariş önerisi, dinamik maliyet/marj takibi, ABC analizi, "ne olur eğer" zam senaryosu ve 30 tekrarlı sentetik talep simülasyonu sunan karar destek sistemi.

## Klasör Yapısı

- `backend/` — Python 3.12, FastAPI, SQLAlchemy 2.0, Alembic, NumPy/SciPy hesaplama çekirdeği, REST API ve simülasyon motoru
- `frontend/` — React tek sayfalık web arayüzü (Kişi 3 — Evla tarafından geliştirilecektir)
- `docs/` — Teknik kararlar ([PLAN.md](docs/PLAN.md)), TR↔EN eşleme ([naming_map.md](docs/naming_map.md)), ER değişiklikleri ([er_changes.md](docs/er_changes.md)), API sözleşmesi ([openapi.json](docs/openapi.json)), **Frontend teslim rehberi ([FRONTEND_HANDOFF.md](docs/FRONTEND_HANDOFF.md))**, simülasyon varsayımları ([simulation_assumptions.md](docs/simulation_assumptions.md)), ön kayıtlı analiz planı ([analysis_plan.md](docs/analysis_plan.md)) ve simülasyon ön bulguları ([results_preview.md](docs/results_preview.md))

---

## Kurulum ve Çalıştırma

### Gereksinimler
- [uv](https://docs.astral.sh/uv/) (Python 3.12 yönetir)
- Docker Desktop (PostgreSQL 17.6 konteyneri için)

### Tek Komutla Docker Kurulumu (PostgreSQL + API)

```powershell
docker compose up -d --build
```

Bu komut `postgres:17.6` veritabanını (`5433` portu), Alembic migration'ını (`upgrade head`), örnek veri yüklemesini (`kds seed`) ve FastAPI sunucusunu (`http://localhost:8000`) tek seferde ayağa kaldırır.

### Yerel Geliştirme İçin Adım Adım Kurulum

#### 1. Veritabanını Başlatma (PostgreSQL)

```powershell
docker compose up -d db
```

> **Not:** `docker-compose.yml`, `postgres:17.6` imajını ve `5433` host portunu kullanır (`kds` / `kds`). İnternet erişimi olmayan ortamlarda `docker compose build api` başarısız olursa yukarıdaki gibi sadece `db` konteynerini başlatıp API'yi aşağıdaki yerel `uv` adımlarıyla çalıştırabilirsiniz.

### 2. Bağımlılıklar, Migration ve Örnek Veri Yükleme

```powershell
cd backend
uv sync --python 3.12
$env:DATABASE_URL = "postgresql+psycopg://kds:kds@localhost:5433/kds"
uv run alembic upgrade head
uv run kds seed --reset
```

### 3. API Sunucusunu Başlatma

```powershell
$env:DATABASE_URL = "postgresql+psycopg://kds:kds@localhost:5433/kds"
uv run uvicorn kds.api.main:app --reload --port 8000
```

- Etkileşimli Swagger UI: `http://localhost:8000/docs`
- CORS `http://localhost:5173` ve `http://localhost:3000` adresleri için varsayılan olarak etkindir.

---

## Testler ve Kod Kalitesi

### Kod Denetimi (Ruff)
```powershell
cd backend
uv run ruff check src tests
```

### Birim, Entegrasyon ve Simülasyon Testleri (SQLite — Hızlı)
```powershell
cd backend
uv run pytest
```

### PostgreSQL Üzerinde Tüm Test Paketi
Test veritabanı (`kds_test`) bir kez oluşturulduktan sonra:
```powershell
docker exec kafe-kds-db-1 psql -U kds -d kds -c "CREATE DATABASE kds_test;"
cd backend
$env:TEST_DATABASE_URL = "postgresql+psycopg://kds:kds@localhost:5433/kds_test"
uv run pytest
```

---

## CLI Komutları (Raporlama ve Simülasyon)

```powershell
cd backend

# OpenAPI şemasını dışa aktar
uv run kds export-openapi --out ..\docs\openapi.json

# Tüm ham maddeler için {0.10, 0.20, 0.30, 0.50} x {%60, %75, %80} zam raporu CSV
uv run kds report scenarios --out ..\docs\scenarios_report.csv

# 30 tekrarlı sentetik Poisson talep CSV dosyalarını üret (tohum 2026001..2026030)
uv run kds sim generate --out ..\sim_output\demand

# Tüm simülasyon senaryolarını çalıştır ve istatistiksel analiz üret
uv run kds sim run --scenario all --out ..\sim_output\all_scenarios

# Var olan çıktı klasörü üzerinde istatistiksel testleri yeniden çalıştır
uv run kds sim analyze ..\sim_output\all_scenarios
```

---

## Frontend (Evla) İçin Hızlı API Rehberi

Ayrıntılı ekran → API tablosu, hata kodları ve teslim notları için [docs/FRONTEND_HANDOFF.md](docs/FRONTEND_HANDOFF.md) dosyasına bakın. Tüm uç noktaların tam şeması [docs/openapi.json](docs/openapi.json) dosyasındadır. Tez Tablo 2.2 ↔ İngilizce API yolları eşlemesi [docs/naming_map.md](docs/naming_map.md) içindedir.

### Örnek İstekler

**1. Ürün maliyetleri ve marj uyarıları (G3, G5):**
```bash
curl "http://localhost:8000/products/costs?threshold=0.80"
```

**2. Satış kaydı ve tek işlemde FIFO stok düşümü (G6, G9):**
```bash
curl -X POST http://localhost:8000/sales \
  -H "Content-Type: application/json" \
  -d '{"items": [{"product_code": "U01", "quantity": 3}]}'
```
*(Yetersiz stokta `409 INSUFFICIENT_STOCK` döner, eksik ham maddeleri listeler ve işlemi geri alır.)*

**3. Gösterge paneli (G11):**
```bash
curl "http://localhost:8000/dashboard"
```

**4. Salt okunur zam senaryosu — Süt +%20 (G14):**
```bash
curl -X POST http://localhost:8000/scenarios/price-increase \
  -H "Content-Type: application/json" \
  -d '{"changes": [{"ingredient_id": 1, "rate": 0.20}], "threshold": 0.75, "only_affected": true}'
```

**5. ABC analizi ve Pareto verisi (G13):**
```bash
curl "http://localhost:8000/analysis/abc"
```
