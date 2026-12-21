# Kafe KDS — Dinamik Reçete, Stok ve Maliyet Yönetimi Karar Destek Sistemi

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)
![PostgreSQL 17.6](https://img.shields.io/badge/PostgreSQL-17.6-4169E1?logo=postgresql&logoColor=white)
![SQLAlchemy 2.0](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00)
![Tests](https://img.shields.io/badge/Tests-54%20passing%20(SQLite%20%26%20PG)-2EA44F)
![Ruff](https://img.shields.io/badge/Lint-Ruff%20Clean-4B275F)

Pamukkale Üniversitesi Mühendislik Fakültesi Lisans Bitirme Tezi kapsamında geliştirilen; tek şubeli bir kafe işletmesi için **reçete (BOM) tabanlı FIFO stok düşümü**, **SKT (bozulma) takibi**, **ROP / raf ömrü sınırlı EOQ sipariş önerisi**, **dinamik maliyet & marj takibi**, **ABC analizi**, **salt okunur zam senaryosu** ve **30 tekrarlı sentetik talep simülasyonu** sunan bütünleşik karar destek sistemi.

---

## Proje Bağlamı ve Ekip

| Rol | Sorumlu | Kapsam |
|---|---|---|
| **Kişi 1 — Endüstri Mühendisliği** | Elif | Matematiksel model, veri seti (24 ham madde, 15 ürün, 65 reçete satırı), simülasyon varsayımlarının doğrulanması |
| **Kişi 2 — Backend & Simülasyon** | Ali Eren | `kds.core` hesaplama çekirdeği, veritabanı şeması, FastAPI REST API (G1–G14), Monte Carlo simülasyon ve istatistiksel analiz |
| **Kişi 3 — Frontend & Editör** | Evla | React tek sayfalık web arayüzü (9 ekran, `frontend/`) ve tez dokümantasyonu |

---

## Sistem Mimarisi

```mermaid
flowchart LR
    UI["React SPA (Evla)"] --> API["FastAPI REST API (30 yol / 39 op)"]
    CLI["Typer CLI (kds)"] --> SVC["Servis Katmanı"]
    CLI --> SIM["Simülasyon Motoru (kds.sim)"]
    API --> SVC
    SVC --> CORE["Saf Formül Çekirdeği (kds.core)"]
    SVC --> DB["PostgreSQL 17.6 / SQLite"]
    SIM --> CORE
```

Ayrıntılı katmanlı mimari, 11 tablolu ER diyagramı, `POST /sales` sequence diyagramı, sipariş önerisi durum makinesi ve tüm matematiksel formüller için **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)** dosyasına bakın.

---

## Öne Çıkan Özellikler (G1–G14)

| Gereksinim | Açıklama |
|---|---|
| **G1, G4** | Ham madde CRUD, paket fiyatından birim fiyat türetme, fiyat değişim geçmişi ve etkilenen ürünlerin anlık marj farkı |
| **G2, G3, G5** | Ürün & reçete (BOM) yönetimi, kaydetmeden reçete önizleme (`recipe-preview`), KDV hariç net fiyat, maliyet ve kritik marj uyarıları |
| **G6** | Atomik satış kaydı (`POST /sales`) — `SELECT ... FOR UPDATE` kilitleme, FIFO stok düşümü; yetersiz stokta `409 INSUFFICIENT_STOCK` ile tam geri alma |
| **G7, G8** | Parti bazlı (`stock_lots`) mal kabul, fire/sayım düzeltmesi ve otomatik SKT bozulma (`SPOILAGE`) yazımı; canlı kapsama günü (`K`) ve durum takibi |
| **G9, G10** | $IP \le ROP$ olduğunda tekil `PENDING` sipariş önerisi (partial unique index); `PENDING → APPROVED → RECEIVED` / `REJECTED` onay akışı |
| **G11** | Tek çağrıda gösterge paneli (`GET /dashboard`): kritik/yeniden sipariş sayıları, günlük satış/ciro, bekleyen öneriler, marj uyarıları, SKT uyarıları |
| **G12** | Esnek modda CSV satış içe aktarımı (`unmet_demands` loglu) ve UTF-8 BOM destekli 8 veri kümesi CSV dışa aktarımı |
| **G13** | Yıllık kullanım değerine göre ABC sınıflandırması ve Pareto grafiği verisi (`GET /analysis/abc`) |
| **G14** | Veritabanını değiştirmeyen salt okunur zam senaryosu (`POST /scenarios/price-increase`) ve başabaş zam oranı ($x^*$) hesabı |

---

## Öne Çıkan Simülasyon Bulguları (`base` senaryo)

30 bağımsız tekrar (`2026001`–`2026030`), 30 günlük ufuk, $\alpha = 0.05$, H2 eşdeğerlik sınırı $\delta = 1.0$ gün, $B = 10000$ bootstrap:

| Politika | Açıklama | Stoksuz Gün (Medyan [IQR]) | Toplam Maliyet TL (Medyan [IQR]) | Bozulma TL (Medyan [IQR]) | Karşılama Oranı |
|---|---|---:|---:|---:|---:|
| **P1 (Önerilen)** | $(s, Q)$ + raf ömrü sınırlı EOQ | **37.00 [4.75]** | **3497.77 [152.37]** | **255.16 [199.92]** | 95.00% |
| **P2** | $(s, Q)$ + klasik sınırsız EOQ | 51.00 [5.75] | 28730.36 [207.11] | 25753.31 [195.92] | 94.00% |
| **P3** | $(R, S)$ haftalık periyodik | 49.00 [4.75] | 9244.83 [227.07] | 2631.02 [244.84] | 95.00% |

- **H1 (P1 vs P3):** Stoksuz gün medyan fark `-13.00` (Wilcoxon $p = 1.70 \times 10^{-6}$); toplam maliyet farkı `-5780.21 TL` (Wilcoxon $p = 1.86 \times 10^{-9}$).
- **H2 (P1 vs P2):** Bozulma farkı **`-25458.30 TL`** (Wilcoxon $p = 1.86 \times 10^{-9}$); $\Delta$ stoksuz gün %95 bootstrap GA `[-14.00, -11.00] <= δ = 1.0` (**H2 desteklenir**).

12 senaryonun tamamı ve kısa raf ömürlü kalem (`H15`, `H20`) analizleri [docs/results_preview.md](docs/results_preview.md) dosyasındadır.

---

## Hızlı Başlangıç

### Tek Komutla Docker Compose (PostgreSQL + Migration + Seed + API + Web Arayüzü)

```powershell
docker compose up -d --build
```

- **Web arayüzü:** `http://localhost:3000` (ayrıntılar: [frontend/README.md](frontend/README.md))
- **REST API:** `http://localhost:8000`
- **Swagger UI:** `http://localhost:8000/docs`
- **Sağlık kontrolü:** `http://localhost:8000/health`
- **Demo verisini bugünün tarihiyle sıfırlama:**
  ```bash
  curl -X POST http://localhost:8000/admin/seed \
    -H "Content-Type: application/json" \
    -d '{"reset": true}'
  ```

### Yerel Geliştirme (`uv` + Python 3.12)

```powershell
# 1. PostgreSQL konteynerini başlat
docker compose up -d db

# 2. Bağımlılıkları kur, migration uygula ve örnek veriyi yükle
cd backend
uv sync --python 3.12
$env:DATABASE_URL = "postgresql+psycopg://kds:kds@localhost:5433/kds"
uv run alembic upgrade head
uv run kds seed --reset

# 3. API sunucusunu geliştirme modunda başlat
uv run uvicorn kds.api.main:app --reload --port 8000
```

> CORS `http://localhost:5173` ve `http://localhost:3000` adresleri için varsayılan olarak etkindir.

---

## Testler, Kod Kalitesi ve CLI

### Kod Denetimi & Test Paketi

```powershell
cd backend

# Ruff statik kod denetimi
uv run ruff check src tests

# SQLite üzerinde hızlı test paketi (54 test)
uv run pytest

# PostgreSQL (kds_test) üzerinde tam doğrulama (54 test)
docker exec kafe-kds-db-1 psql -U kds -d kds -c "CREATE DATABASE kds_test;"
$env:TEST_DATABASE_URL = "postgresql+psycopg://kds:kds@localhost:5433/kds_test"
uv run pytest
```

### Raporlama ve Simülasyon CLI Komutları

```powershell
cd backend

# OpenAPI şemasını dışa aktar
uv run kds export-openapi --out ..\docs\openapi.json

# {0.10, 0.20, 0.30, 0.50} × {0.60, 0.75, 0.80} zam raporu CSV
uv run kds report scenarios --out ..\docs\scenarios_report.csv
uv run kds report scenarios --source db --out ..\docs\scenarios_db_report.csv

# 30 tekrarlı sentetik Poisson talep üret ve tüm simülasyon senaryolarını çalıştır
uv run kds sim generate --out ..\sim_output\demand
uv run kds sim run --scenario all --out ..\sim_output\all_scenarios
uv run kds sim analyze ..\sim_output\all_scenarios
```

---

## Dokümantasyon Haritası

| Belge | İçerik |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Katmanlı mimari, 11 tablolu ER diyagramı, satış FIFO ve sipariş önerisi akışları, formüller |
| [docs/API_REFERENCE.md](docs/API_REFERENCE.md) | 30 yol / 39 operasyon tam REST API referansı, hata kodları, 8 CSV veri kümesi ve `curl` örnekleri |
| [docs/FRONTEND_HANDOFF.md](docs/FRONTEND_HANDOFF.md) | Evla için tek sayfalık Türkçe teslim rehberi (9 ekran → API tablosu ve UI aksiyonları) |
| [docs/openapi.json](docs/openapi.json) | TypeScript tip üretimine hazır OpenAPI 3.1 JSON sözleşmesi |
| [docs/naming_map.md](docs/naming_map.md) | Tez Türkçe adları (Tablo 2.2, Şekil 2.3) ↔ İngilizce kod/DB/API eşleme tablosu |
| [docs/er_changes.md](docs/er_changes.md) | Ara rapor ER diyagramına (Şekil 2.3) eklenen alan ve tablo gerekçeleri |
| [docs/PLAN.md](docs/PLAN.md) | Mimari kararlar, iş kuralları ve uygulama planı özeti |
| [docs/simulation_assumptions.md](docs/simulation_assumptions.md) | Ön kayıtlı simülasyon varsayımları (A1–A8) |
| [docs/analysis_plan.md](docs/analysis_plan.md) | Ön kayıtlı hipotez ve istatistiksel analiz planı (H1, H2) |
| [docs/results_preview.md](docs/results_preview.md) | 12 senaryo simülasyon sonuçları ve Wilcoxon / bootstrap özetleri |
| [docs/PROGRESS.md](docs/PROGRESS.md) | Geliştirme ve doğrulama ilerleme kaydı |

---

## Klasör Yapısı

```text
kafe-kds/
├── docker-compose.yml        # PostgreSQL 17.6 + FastAPI yığını
├── README.md                 # Proje vitrini ve hızlı başlangıç
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml        # uv bağımlılıkları, ruff ve pytest ayarları
│   ├── alembic/              # Veritabanı migration dosyaları
│   ├── src/kds/
│   │   ├── api/              # FastAPI router'ları, şemalar, hata yönetimi
│   │   ├── core/             # Saf matematiksel formüller, ABC, senaryo
│   │   ├── data/             # Referans CSV veri seti ve parameters.json
│   │   ├── db/               # SQLAlchemy 2.0 ORM modelleri ve session
│   │   ├── services/         # İş mantığı ve transaction servisleri
│   │   ├── sim/              # Simülasyon ve istatistiksel analiz motoru
│   │   └── cli.py            # Typer CLI (kds)
│   └── tests/                # Birim, golden, entegrasyon, denetim ve sim testleri (54)
├── frontend/                 # React SPA için ayrılmış klasör (Kişi 3 — Evla)
└── docs/                     # Mimari, API, teslim rehberi, OpenAPI ve tez belgeleri
```
