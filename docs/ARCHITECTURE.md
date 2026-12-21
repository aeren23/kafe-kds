# Sistem Mimarisi — Kafe KDS

Bu belge, **Kafe KDS** (*Dinamik Reçete, Stok ve Maliyet Yönetimi İçin Bütünleşik Bir Karar Destek Sistemi*) backend mimarisini, veritabanı şemasını, çekirdek matematiksel formüllerini, kritik iş akışlarını ve simülasyon altyapısını teknik düzeyde açıklar.

---

## 1. Katmanlı Mimari Genel Bakış

Sistem, hesaplama mantığını web ve veritabanı katmanlarından izole eden temiz bir katmanlı mimariye sahiptir. Böylece aynı formüller hem canlı REST API servislerinde hem de toplu Monte Carlo simülasyonlarında birebir yeniden kullanılır.

```mermaid
flowchart TD
    FE["Frontend SPA (React / Vite)"] -->|"HTTP JSON / CSV"| API["FastAPI Router & Pydantic Şema Katmanı"]
    CLI["Typer CLI (kds seed / report / sim)"] --> SVC["Servis Katmanı (kds.services)"]
    CLI --> SIM["Simülasyon Motoru (kds.sim)"]
    API --> ERR["Birleşik Hata Yöneticisi (api/errors.py)"]
    API --> SVC
    SVC --> CORE["Saf Matematik Çekirdeği (kds.core)"]
    SVC --> ORM["SQLAlchemy 2.0 ORM (kds.db)"]
    SIM --> CORE
    ORM --> PG["PostgreSQL 17.6 (Docker / Üretim)"]
    ORM --> SQ["SQLite (Hızlı Birim & Entegrasyon Testleri)"]
```

### Klasör Sorumlulukları (`backend/src/kds/`)

| Paket | Sorumluluk |
|---|---|
| `api/` | FastAPI uygulaması, router'lar, Pydantic v2 şemaları, yuvarlama yardımcıları, birleşik hata yöneticisi |
| `services/` | Veritabanı transaction yönetimi, iş kuralları (satış, FIFO stok, SKT, öneri akışı, maliyet, dashboard, CSV I/O) |
| `core/` | Veritabanından tamamen bağımsız saf Python formülleri (`formulas.py`, `abc.py`, `scenario.py`, `policies.py`) |
| `db/` | Taşınabilir SQLAlchemy 2.0 modelleri (`native_enum=False`), session yönetimi ve Alembic migration desteği |
| `data/` | Tez Excel/Ek B referans verisinden çıkarılan seed CSV'leri ve `parameters.json` yükleyicisi |
| `sim/` | 30 tekrarlı sentetik Poisson talep üretici, günlük FIFO/SKT simülatörü, duyarlılık deneyleri ve istatistiksel testler |
| `cli.py` | Yönetim, OpenAPI dışa aktarım, senaryo raporu ve simülasyon CLI komutları |

---

## 2. Veritabanı ER Diyagramı (11 Tablo)

Şema, tezdeki Şekil 2.3'e dayanır ve çalışma zamanı parametreleri (`settings`) ile esnek CSV içe aktarım eksikleri (`unmet_demands`) için iki yeni tablo içerir. Ayrıntılı TR ↔ EN eşleme [naming_map.md](naming_map.md) ve şema değişiklik gerekçeleri [er_changes.md](er_changes.md) içindedir.

```mermaid
erDiagram
    ingredients ||--o{ recipe_items : "kullanilir"
    products ||--o{ recipe_items : "icerir"
    ingredients ||--o{ price_history : "fiyat_degisimi"
    sales ||--|{ sale_items : "kalem"
    products ||--o{ sale_items : "satilir"
    ingredients ||--o{ stock_lots : "parti"
    purchase_suggestions ||--o{ stock_lots : "mal_kabul"
    ingredients ||--o{ stock_movements : "hareket"
    stock_lots ||--o{ stock_movements : "kaynak_parti"
    sales ||--o{ stock_movements : "satis_dusumu"
    ingredients ||--o{ purchase_suggestions : "siparis_onerisi"
    sales ||--o{ unmet_demands : "eksik_talep"
    ingredients ||--o{ unmet_demands : "eksik_ham_madde"

    ingredients {
        int id PK
        varchar code UK
        varchar name
        varchar unit "ml | g | set"
        numeric package_size
        numeric package_price
        numeric waste_rate
        int lead_time_days
        numeric order_cost
        int shelf_life_days
        bool active
        datetime created_at
    }
    products {
        int id PK
        varchar code UK
        varchar name
        numeric menu_price
        numeric planned_daily_sales
        bool active
    }
    recipe_items {
        int id PK
        int product_id FK
        int ingredient_id FK
        numeric net_quantity
    }
    price_history {
        int id PK
        int ingredient_id FK
        numeric old_unit_price
        numeric new_unit_price
        numeric old_package_price
        numeric new_package_price
        numeric old_package_size
        numeric new_package_size
        datetime changed_at
    }
    sales {
        int id PK
        datetime sold_at
        numeric total_amount
        varchar source "api | import"
    }
    sale_items {
        int id PK
        int sale_id FK
        int product_id FK
        int quantity
        numeric unit_price
        numeric unit_cost
    }
    stock_lots {
        int id PK
        int ingredient_id FK
        date received_date
        date expiry_date
        numeric initial_quantity
        numeric remaining_quantity
        numeric unit_cost
        int purchase_suggestion_id FK
    }
    stock_movements {
        int id PK
        int ingredient_id FK
        int lot_id FK
        int sale_id FK
        varchar type "SALE | RECEIPT | WASTE | COUNT_ADJUSTMENT | SPOILAGE"
        numeric quantity
        datetime occurred_at
        text note
    }
    purchase_suggestions {
        int id PK
        int ingredient_id FK
        numeric quantity
        varchar status "PENDING | APPROVED | RECEIVED | REJECTED"
        varchar reason
        numeric rop_at_creation
        numeric ip_at_creation
        datetime created_at
        datetime decided_at
        date expected_delivery
        datetime received_at
    }
    settings {
        varchar key PK
        numeric value
        varchar value_text
    }
    unmet_demands {
        int id PK
        int sale_id FK
        int ingredient_id FK
        numeric quantity
        datetime occurred_at
    }
```

### Kritik Bütünlük Kısıtları
- **`recipe_items`**: `(product_id, ingredient_id)` tekil ve `net_quantity > 0`.
- **`purchase_suggestions`**: PostgreSQL ve SQLite'ta kısmi tekillik indeksi (`ix_purchase_suggestions_open_ingredient`) ile aynı ham madde için `status IN ('PENDING', 'APPROVED')` durumunda **en fazla bir açık öneri** bulunabilir.
- **`ingredients` & `products`**: Silme uç noktaları ilişkili kayıt varsa `409 INVALID_STATE` döndürür; `active = false` ile pasife alma önerilir.
- **`unmet_demands`**: `quantity > 0` kısıtı; yalnızca esnek (`lenient`) CSV içe aktarımında oluşur.

---

## 3. Kritik İş Akışları

### 3.1. Satış Kaydı ve Atomik FIFO Stok Düşümü (`POST /sales`)

Canlı satış uç noktası tek bir veritabanı transaction'ı içinde çalışır. Eşzamanlı stok çakışmalarını ve deadlock riskini önlemek için ham maddeler **artan `ingredient_id` sırasıyla** `SELECT ... FOR UPDATE` ile kilitlenir.

```mermaid
sequenceDiagram
    participant C as İstemci / Frontend
    participant R as sales Router
    participant S as sales Service
    participant DB as PostgreSQL / SQLite

    C->>R: POST /sales (ürün kalemleri)
    R->>S: create_sale()
    S->>DB: Ürünleri ve reçeteleri yükle (pasif/reçetesiz -> 422)
    S->>DB: Ham madde satırlarını artan ID sırasıyla kilitle (FOR UPDATE)
    S->>DB: SKT dolmuş partileri SPOILAGE olarak yaz
    S->>DB: Kullanılabilir stok (received_date <= as_of < expiry_date) kontrolü
    alt Herhangi bir ham madde yetersiz
        S->>DB: ROLLBACK
        S-->>C: 409 INSUFFICIENT_STOCK (eksik ham maddeler listesi)
    else Stok yeterli
        S->>DB: Sale ve SaleItem (anlık unit_cost snapshot) ekle
        S->>DB: FIFO (received_date, id) sırasıyla parti düş & SALE hareketi yaz
        S->>DB: IP <= ROP ise yeni PENDING sipariş önerisi üret
        S->>DB: COMMIT
        S-->>C: 201 Created (deductions, new_suggestions, warnings)
    end
```

> **CSV İçe Aktarımı Farkı (`POST /data/import/sales`):** Tarihsel/sentetik veri yüklemelerinde işlemin yarıda kalmaması için *esnek (lenient)* mod kullanılır. Mevcut stok kadar FIFO düşüm yapılır, eksik kalan kısım `unmet_demands` tablosuna kaydedilir ve hareketli ortalama talep hesabına ($\bar{d}_j$) dahil edilir.

### 3.2. Sipariş Önerisi Yaşam Döngüsü

```mermaid
stateDiagram-v2
    [*] --> PENDING: "IP <= ROP (satış, fire, SKT veya evaluate)"
    PENDING --> APPROVED: "POST /purchase-suggestions/{id}/decision (approve)"
    PENDING --> REJECTED: "POST /purchase-suggestions/{id}/decision (reject)"
    APPROVED --> RECEIVED: "POST /stock/receipts (otomatik veya bagli teslim)"
    REJECTED --> [*]
    RECEIVED --> [*]
```

- `PENDING` aşamasındaki öneriler yoldaki stok sayılmaz.
- `APPROVED` durumuna geçtiğinde `expected_delivery = karar_tarihi + lead_time_days` atanır ve miktarı stok pozisyonuna ($IP = I + O$) dahil edilir.
- Mal kabul (`POST /stock/receipts`) sırasında yeni parti `expiry_date = received_date + shelf_life_days` ile açılır ve eşleşen `APPROVED` öneri otomatik olarak `RECEIVED` durumuna kapanır.
- İleri tarihli mal kabul (`received_date > bugün`) kaydedildiğinde `expire_lots` yalnızca `min(received_date, bugün)` için çalıştırılır; böylece kısa raf ömürlü mevcut partiler erken fireye düşmez.

---

## 4. Çekirdek Matematiksel Formüller (`kds.core`)

Tüm formüller veritabanından bağımsız, yuvarlamasız `float` hassasiyetle hesaplanır; yuvarlama yalnızca API yanıt sınırında yapılır (`api/rounding.py`).

| Kavram | Formül |
|---|---|
| Birim Fiyat | $p_j = \text{package\_price}_j / \text{package\_size}_j$ |
| Brüt Miktar (fire düzeltmeli) | $b_{ij} = \text{net}_{ij} / (1 - w_j)$ |
| Porsiyon Maliyeti | $C_i = \sum_j b_{ij} \cdot p_j$ |
| KDV Hariç Net Satış Fiyatı | $P_i^{\text{net}} = P_i / (1 + k)$ |
| Brüt Kâr Marjı | $m_i = (P_i^{\text{net}} - C_i) / P_i^{\text{net}}$ |
| Günlük Talep Standart Sapması | $\sigma_j = CV \cdot \bar{d}_j$ |
| Güvenlik Stoku (Safety Stock) | $SS_j = z \cdot \sigma_j \cdot \sqrt{L_j}$ |
| Yeniden Sipariş Noktası (ROP) | $ROP_j = \bar{d}_j \cdot L_j + SS_j$ |
| Ekonomik Sipariş Miktarı (EOQ) | $Q_j^* = \sqrt{\frac{2 \cdot (\bar{d}_j \cdot D) \cdot K_j}{h \cdot p_j}}$ |
| Raf Ömrüyle Sınırlı Sipariş | $\tilde{Q}_j = \min(Q_j^*, \bar{d}_j \cdot E_j)$ |
| Yeterlilik Süresi (Kapsama Günü) | $K_j = I_j / \bar{d}_j$ |
| Başabaş Zam Oranı | $x_{ij}^* = \frac{P_i^{\text{net}}(1 - m_{\min}) - C_i}{b_{ij} \cdot p_j}$ |

### Talep Tahmin Geçişi (`services/demand.py`)
- **İlk 14 günden az satış geçmişi (`planned`):** $\bar{d}_j = \sum_i s_i \cdot b_{ij}$ (aktif ürünlerin planlanan günlük satışlarından).
- **14. günden itibaren (`moving_average`):** `as_of` tarihine kadarki son $\min(\text{geçen gün}, 28)$ takvim günündeki gerçekleşen `SALE` tüketimleri ile `unmet_demands` toplamının pencere gün sayısına bölümü.

### Stok Durum Kuralları (`core/policies.py`)
1. `CRITICAL`: $K_j \le L_j$ (mevcut stok tedarik süresini karşılamıyor)
2. `REORDER`: $K_j > L_j$ ve $IP_j \le ROP_j$
3. `OK`: diğer tüm durumlar

---

## 5. Simülasyon ve İstatistiksel Doğrulama (`kds.sim`)

Ön kayıtlı varsayımlar [simulation_assumptions.md](simulation_assumptions.md) (A1–A8) ve analiz planı [analysis_plan.md](analysis_plan.md) dosyalarında tutulur.

- **Karşılaştırılan politikalar:**
  - **P1 (Önerilen):** $(s, Q)$ sürekli gözden geçirme + raf ömrü sınırlı EOQ ($\tilde{Q}_j$).
  - **P2 (Sınırsız EOQ):** $(s, Q)$ + klasik sınırsız $Q_j^*$.
  - **P3 (Periyodik Gözden Geçirme):** $(R, S)$ haftalık periyot ($R = 7$).
- **Deney tasarımı:** 30 bağımsız tekrar (tohumlar `2026001`–`2026030`), 30 günlük ufuk, baz + 11 duyarlılık senaryosu (toplam 12 senaryo).
- **İstatistiksel testler:** Eşleştirilmiş Wilcoxon işaretli sıralar testi ($\alpha = 0.05$) ve $B = 10000$ tekrarlı %95 percentile bootstrap güven aralığı (H2 eşdeğerlik sınırı $\delta = 1.0$ gün).
- **Sonuçlar:** Tüm senaryo tabloları [results_preview.md](results_preview.md) dosyasındadır.

---

## 6. Çalışma Zamanı ve Taşınabilirlik Kararları

- **Saat dilimi:** `Europe/Istanbul` yerel saatinde naive `datetime` (`kds/clock.py`). Docker konteynerinde `TZ=Europe/Istanbul` ayarlıdır.
- **Yuvarlama politikası (`api/rounding.py`):** Para ve miktarlar `2`, oranlar (marj, pay, fire, KDV) `4`, birim fiyatlar `6` ondalık basamakla serileştirilir.
- **Sayısal depolama:** Veritabanında `Numeric` sütunlar (`18,6` miktar, `18,8` birim fiyat, `12,2` para).
- **Admin güvenliği:** `POST /admin/seed` uç noktası `ALLOW_ADMIN` ortam değişkeniyle korunur; `false` olduğunda `403 FORBIDDEN` döndürür.
- **CORS:** `http://localhost:5173` ve `http://localhost:3000` varsayılan olarak izinlidir; `CORS_ORIGINS` ile özelleştirilebilir.
