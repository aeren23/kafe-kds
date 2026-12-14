# Simülasyon Varsayımları (A1–A8)

Bu belge, tez Bölüm 2.2, 2.3 ve 2.4'te tanımlanan kontrollü simülasyon deneyinde uygulama düzeyinde netleştirilen operasyonel varsayımları belgeler. Tüm varsayımlar `backend/src/kds/sim/config.py` içinde tek bir merkezi yapılandırma nesnesinde toplanmıştır.

> **Not:** Tezde Endüstri Mühendisliği modelinden sorumlu olan **Elif ELİBOL** tarafından gözden geçirilip onaylanması gereken tasarım noktaları aşağıda işaretlenmiştir.

---

## A1 — Sentetik Talep Üretimi *(Elif onayı bekliyor)*
- **Tekrar ve tohum:** $r = 1, \dots, 30$ tekrar için sabit tohum `seed = 2026000 + r` (`2026001`–`2026030`) kullanılır.
- **Üretim yöntemi:** `rng = np.random.default_rng(seed)` ile tek çağrıda `rng.poisson(lam)` üretilir; `lam` matrisi $(30, 15)$ boyutundadır (satırlar gün $t = 1 \dots 30$, sütunlar kod sırasıyla `U01`–`U15`).
- **Takvim ve hafta sonu çarpanı:** Gün 1 = Pazartesi `2027-01-04` olarak sabitlenmiştir. Gün çarpanı $g(t)$: hafta içi (Pazartesi–Cuma) $7 / (5 + 2 \times 1{,}4) = 7 / 7{,}8$, hafta sonu (Cumartesi–Pazar) $1{,}4 \times 7 / 7{,}8$ alınır (haftalık ortalama $= 1{,}0$ korunur). Duyarlılık senaryolarında hafta sonu çarpanı $1{,}2$ ve $1{,}6$ için ölçek paydası $5 + 2m$ olarak güncellenir.

## A2 — Ham Madde Tüketiminin Bağımsızlığı *(Elif onayı bekliyor)*
- Her $t$ gününde her $j$ ham maddesinin brüt talebi $c_{tj} = \sum_i \text{satış}_{ti} \cdot b_{ij}$ olarak hesaplanır.
- Bir ham madde stoksuz kalsa bile diğer ham maddelerin tüketimi engellenmez; ham maddeler bağımsız simüle edilir. Bu yaklaşım, tezdeki ham madde-günü ($24 \times 30 = 720$) ve ham madde bazlı stoksuz gün / kayıp talep metrikleriyle uyumludur.

## A3 — Gün İçi İşlem Sırası *(Elif onayı bekliyor)*
Tez Bölüm 2.4'e uygun olarak her gün $t \in \{1, \dots, 30\}$ aşağıdaki sırayla yürütülür:
1. Gün $t$ başında planlanan teslimatlar yeni parti olarak stoğa eklenir.
2. Son kullanma tarihi dolan partiler ($\text{expiry\_date} \le t$) atılır ve $W_j$'ye eklenir.
3. Günlük talep $c_{tj}$, en eski teslim tarihli partiden başlanarak (FIFO) karşılanır; karşılanamayan kısım varsa ertelenmez (backorder yok), ham madde $j$ için stoksuz gün sayacı $+1$ artar ve karşılanamayan miktar/değer kaydedilir.
4. Gün sonu eldeki stok $I_{jt}$ ve stok pozisyonu $IP_j = I_{jt} + O_j$ hesaplanır.
5. Seçilen sipariş politikası (P1, P2 veya P3) uygulanır.

## A4 — Tedarik Süresi ve Teslim Günü *(Elif onayı bekliyor)*
- Gün $t$ sonunda verilen bir siparişin fiilen $t+1$ sabahı işleme girdiği kabul edilir; dolayısıyla $L_j$ günlük tedarik süresi sonunda sipariş **$t + L_j + 1$. günün başında** (Adım 1'de) stoğa girer.
- Bu zamanlama, gün $t$ sonu ile teslim arasında tam $L_j$ günlük ($t+1, \dots, t+L_j$) tüketimin eldeki stok + yoldaki siparişlerden karşılanmasını sağlar ve Denklem (2.5)'teki $ROP_j = \bar{d}_j L_j + SS_j$ formülüyle birebir tutarlıdır.

## A5 — Parti Yaşı ve Başlangıç Stokları *(Elif onayı bekliyor)*
- Gün $r$'de teslim alınan bir partinin son kullanma tarihi $\text{expiry\_date} = r + E_j$ olarak tanımlanır (teslim günü dahil $E_j$ tam gün tüketilebilir; $t = r + E_j$ günü Adım 2'de atılır).
- **Baz senaryo:** Başlangıç stoklarının tamamı Gün 1 başında taze teslim alınmış kabul edilir ($r = 1 \Rightarrow \text{expiry} = 1 + E_j$).
- **Yaşlı başlangıç duyarlılık senaryosu (`aged_initial`):** Başlangıç partilerinin raf ömrünün yarısını doldurduğu varsayılır: $\text{expiry} = 1 + \lceil E_j / 2 \rceil$ (ör. $E=3$ krema için başlangıç partisi 2 gün dayanır, Gün 3 başında atılır).

## A6 — Karşılaştırılan Politikalar (P1, P2, P3) *(Elif onayı bekliyor)*
- Politika parametreleri ($\bar{d}_j, \sigma_j, SS_j, ROP_j, Q_j^*, \tilde{Q}_j, Y_j$) dönem başında planlanan tüketimden bir kez hesaplanır ve 30 gün boyunca sabit tutulur.
- **P1 (`shelf_life_capped` $(s, Q)$):** Gün sonunda $IP_j \le ROP_j$ ise $\tilde{Q}_j = \min(Q_j^*, \bar{d}_j E_j)$ kadar sipariş verilir.
- **P2 (`uncapped_eoq` $(s, Q)$):** Gün sonunda $IP_j \le ROP_j$ ise $Q_j^*$ kadar sipariş verilir.
- **P3 (`periodic_review` $(R, S)$, $R=7$):** Yalnızca gözden geçirme günleri $t \in \{1, 8, 15, 22, 29\}$ sonunda $IP_j < Y_j$ ise $Y_j - IP_j$ kadar sipariş verilir (raf ömrü kısıtı uygulanmaz).
- Tüm politikalarda her gün ham madde başına en fazla bir sipariş verilir; $IP_j$ yoldaki siparişleri içerdiği için mükerrer sipariş oluşmaz.

## A7 — Performans ve Maliyet Metrikleri *(Elif onayı bekliyor)*
- **Birincil ölçüt:** 30 günde 24 ham madde üzerinden toplanan toplam stoksuz gün sayısı ($\sum_j \text{stoksuz\_gün}_j$).
- **30 günlük toplam stok maliyeti ($TC$, Denklem 2.16):**
  $$TC = \sum_{j} \left( n_j S_j + \frac{h c_j}{365} \sum_{t=1}^{30} I_{jt} + c_j W_j \right)$$
  Dönem içinde verilen siparişler için $n_j$ sipariş maliyeti sayılır; henüz 30. gün sonunda teslim alınmamış yoldaki siparişlerin satın alma/bozulma maliyeti $TC$'ye eklenmez.
- **İkincil göstergeler:** Sipariş / elde tutma / bozulma maliyet bileşenleri, bozulma değeri ($\sum c_j W_j$), ortalama stok değeri ($\sum c_j \bar{I}_j$), değer ağırlıklı karşılama oranı (fill rate) ve karşılanamayan talep miktarı ile satın alma değeri (ayrı kayıp göstergesi).

## A8 — Duyarlılık Analizi $z$ Tablosu *(Elif onayı bekliyor)*
- Servis düzeyine karşılık gelen standart normal değerler tez Tablo B.1 ile uyumlu sabit tablodan alınır:
  - `%90` $\rightarrow z = 1{,}28$
  - `%95` $\rightarrow z = 1{,}65$
  - `%99` $\rightarrow z = 2{,}33$
