# Ön Kayıtlı İstatistiksel Analiz Planı (Pre-Registered Analysis Plan)

Bu analiz planı, tez Bölüm 2.9 gereğince simülasyon deneyleri çalıştırılmadan önce oluşturulup sürüm denetimine kaydedilmiştir.

## 1. Deney Birimi ve Eşleştirme
- Her senaryo, $R_{\text{rep}} = 30$ bağımsız tekrar üzerinden yürütülür (`seed = 2026001..2026030`).
- Tüm politikalar (**P1**, **P2**, **P3**) her tekrarda aynı $30 \times 15$ sentetik ürün talep matrisini ve aynı başlangıç stoklarını paylaşır; dolayısıyla politika karşılaştırmaları **eşleştirilmiş** (paired) tasarıma dayanır.

## 2. Hipotez Testleri

### H1 — Sipariş Politikası (P1 vs. P3)
- **Birincil ölçüt:** 30 gün boyunca 24 ham madde üzerinden toplam stoksuz gün sayısı.
- **İkincil ölçütler:** 30 günlük toplam stok maliyeti ($TC$) ve bozulma nedeniyle atılan ürün değeri ($\sum c_j W_j$).
- **Test:** 30 eşleştirilmiş fark ($P1 - P3$) üzerinde iki yönlü **Wilcoxon işaretli sıralar testi** (`scipy.stats.wilcoxon(x, y, alternative="two-sided")`), anlamlılık düzeyi $\alpha = 0{,}05$.
- **Tanımlayıcı özet:** Farkların medyanı ve çeyrekler açıklığı ($IQR = Q_{75} - Q_{25}$). Tüm farklar sıfır olduğunda $p = 1{,}0$ raporlanır ve test edilmeyecek kadar özdeş olduğu not edilir.

### H2 — Raf Ömrü Kısıtı (P1 vs. P2)
- **Bozulma değeri:** 30 eşleştirilmiş fark ($P1 - P2$) üzerinde iki yönlü Wilcoxon işaretli sıralar testi ($\alpha = 0{,}05$).
- **Stoksuz gün eşdeğerlik / zarar sınırı ($\delta = 1$ gün):**
  - Her tekrarda $\Delta_r = \text{stoksuz\_gün}(P1)_r - \text{stoksuz\_gün}(P2)_r$ hesaplanır ($720$ ham madde-günü içinde en fazla $1$ ek stoksuz gün kabul sınırımızdır).
  - $\Delta$ medyanı için $B = 10{.}000$ tekrarlı, sabit tohumlu (`seed = 2026`) **%95 yüzdelik bootstrap güven aralığı** (`[q2.5, q97.5]`) hesaplanır.
  - **Karar kuralı:**
    - Üst sınır $\le 1{,}0$ ise: stoksuz kalma artışı kabul edilebilir sınırlar içindedir (**H2 desteklenir**).
    - Alt sınır $> 1{,}0$ ise: raf ömrü kısıtı stoksuz kalmayı kabul edilemeyecek ölçüde artırır (**kabul edilemez artış**).
    - Aralık $1{,}0$'ı içeriyorsa (alt $\le 1{,}0 <$ üst): **belirsiz** olarak raporlanır.

## 3. Duyarlılık Analizleri (Betimleyici)
Aşağıdaki tek faktörlü duyarlılık senaryoları aynı 30 talep serisi üzerinde çalıştırılarak betimleyici biçimde raporlanır:
1. **Servis düzeyi:** `%90` ($z=1{,}28$) ve `%99` ($z=2{,}33$) (`service_90`, `service_99`).
2. **Tedarik süresi:** Tüm ham maddeler için $L_j \in \{1, 2, 4\}$ gün (`lead_1`, `lead_2`, `lead_4`).
3. **Fire oranı:** Tüm $f_j$ değerlerinin $\times 0{,}5$ ve $\times 1{,}5$ ölçeklenmesi (hem tüketim $b_{ij}$ hem politika parametreleri güncellenir: `waste_050`, `waste_150`).
4. **Gerçekleşen CV:** Varsayılan $CV = 0{,}25$ yerine baz sentetik talep havuzundan ($30 \times 30 = 900$ ham madde-günü) her $j$ için ölçülen gerçekleşen $CV_j = s_j / \bar{d}_j$ (`ddof=1`) ile güvenlik stoğu ve $ROP$/$Y$ hesabı (`realized_cv`).
5. **Yaşlı başlangıç stoğu:** Başlangıç partilerinin raf ömrünün yarısını doldurduğu senaryo (`aged_initial`).
6. **Hafta sonu çarpanı:** `1.2` ve `1.6` (`weekend_12`, `weekend_16`).

## 4. Özel Alt Rapor
- Sabit periyotlu politikada ($R = 7$ gün) raf ömrü gözden geçirme aralığından kısa olan **Krema (`H15`, $E=3$)** ve **Tost ekmeği (`H20`, $E=5$)** kalemlerinin P1/P2/P3 altındaki bozulma ve stoksuz gün değerleri ayrıca raporlanır.
