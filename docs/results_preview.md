# Simülasyon Sonuçları ve İstatistiksel Analiz Özeti

- **Tekrar sayısı:** 30 (tohumlar `2026001`–`2026030`)
- **Dönem:** 30 gün (Başlangıç: Pazartesi `2027-01-04`)
- **Anlamlılık düzeyi:** $\alpha = 0.05$ | **H2 eşdeğerlik sınırı:** $\delta = 1.0$ gün | **Bootstrap:** $B = 10000$ (tohum `2026`)

## Senaryo: `base` — Baz senaryo (Tablo B.1/B.2 parametreleri)

| Politika | Stoksuz Gün (Medyan [IQR]) | Toplam Maliyet TL (Medyan [IQR]) | Bozulma TL (Medyan [IQR]) | Ort. Stok Değeri TL (Ort.) | Kayıp Talep TL (Ort.) | Karşılama Oranı (Ort.) |
|---|---:|---:|---:|---:|---:|---:|
| P1 | 37.00 [4.75] | 3497.77 [152.37] | 255.16 [199.92] | 51873.25 | 4892.90 | 95.00% |
| P2 | 51.00 [5.75] | 28730.36 [207.11] | 25753.31 [195.92] | 57536.51 | 5815.01 | 94.00% |
| P3 | 49.00 [4.75] | 9244.83 [227.07] | 2631.02 [244.84] | 14649.79 | 5176.34 | 95.00% |

- **H1 (P1 vs P3 — Stoksuz gün):** medyan fark = `-13.00` (IQR `5.50`), Wilcoxon $p = 1.70084e-06$
- **H1 (P1 vs P3 — Toplam maliyet):** medyan fark = `-5780.21` TL (IQR `227.10`), Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — Bozulma değeri):** medyan fark = `-25458.30` TL, Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — $\Delta$ stoksuz gün %95 bootstrap GA):** gözlenen medyan = `-13.00`, GA = `[-14.00, -11.00]` → **H2 desteklenir (üst sınır <= δ; stoksuz gün artışı kabul edilebilir).**

### Kısa Raf Ömürlü Kalemler (H15 Krema [E=3] ve H20 Tost Ekmeği [E=5]) — P1 vs P2 vs P3

| Kalem | Politika | Ort. Stoksuz Gün | Ort. Bozulma Miktarı | Ort. Bozulma TL | Ort. Toplam Maliyet TL |
|---|---|---:|---:|---:|---:|
| H15 Krema (E=3) | P1 | 7.10 | 528.89 | 84.62 | 677.11 |
| H15 Krema (E=3) | P2 | 13.53 | 60927.70 | 9748.43 | 10068.67 |
| H15 Krema (E=3) | P3 | 16.43 | 5087.69 | 814.03 | 1115.60 |
| H20 Tost ekmeği (E=5) | P1 | 5.33 | 1113.89 | 153.16 | 411.53 |
| H20 Tost ekmeği (E=5) | P2 | 10.00 | 101293.94 | 13927.92 | 14169.00 |
| H20 Tost ekmeği (E=5) | P3 | 10.00 | 12864.09 | 1768.81 | 1976.58 |

## Senaryo: `service_90` — Servis düzeyi %90 (z = 1.28)

| Politika | Stoksuz Gün (Medyan [IQR]) | Toplam Maliyet TL (Medyan [IQR]) | Bozulma TL (Medyan [IQR]) | Ort. Stok Değeri TL (Ort.) | Kayıp Talep TL (Ort.) | Karşılama Oranı (Ort.) |
|---|---:|---:|---:|---:|---:|---:|
| P1 | 40.50 [4.75] | 3461.54 [176.67] | 238.66 [181.32] | 51552.07 | 5196.32 | 95.00% |
| P2 | 52.50 [4.75] | 28724.23 [203.54] | 25753.31 [195.92] | 57215.96 | 6041.66 | 94.00% |
| P3 | 52.00 [8.75] | 9066.86 [240.02] | 2479.07 [244.84] | 13837.82 | 5252.41 | 95.00% |

- **H1 (P1 vs P3 — Stoksuz gün):** medyan fark = `-14.00` (IQR `5.00`), Wilcoxon $p = 1.688e-06$
- **H1 (P1 vs P3 — Toplam maliyet):** medyan fark = `-5598.93` TL (IQR `223.75`), Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — Bozulma değeri):** medyan fark = `-25458.30` TL, Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — $\Delta$ stoksuz gün %95 bootstrap GA):** gözlenen medyan = `-12.00`, GA = `[-13.00, -11.00]` → **H2 desteklenir (üst sınır <= δ; stoksuz gün artışı kabul edilebilir).**

## Senaryo: `service_99` — Servis düzeyi %99 (z = 2.33)

| Politika | Stoksuz Gün (Medyan [IQR]) | Toplam Maliyet TL (Medyan [IQR]) | Bozulma TL (Medyan [IQR]) | Ort. Stok Değeri TL (Ort.) | Kayıp Talep TL (Ort.) | Karşılama Oranı (Ort.) |
|---|---:|---:|---:|---:|---:|---:|
| P1 | 33.00 [5.75] | 3521.72 [211.78] | 279.22 [217.35] | 52358.17 | 4383.17 | 96.00% |
| P2 | 48.50 [5.00] | 28739.16 [225.31] | 25753.31 [195.92] | 58011.37 | 5373.08 | 95.00% |
| P3 | 48.00 [4.00] | 9612.04 [222.45] | 2910.29 [244.84] | 16161.41 | 5110.33 | 95.00% |

- **H1 (P1 vs P3 — Stoksuz gün):** medyan fark = `-15.00` (IQR `4.75`), Wilcoxon $p = 1.64577e-06$
- **H1 (P1 vs P3 — Toplam maliyet):** medyan fark = `-6079.17` TL (IQR `196.93`), Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — Bozulma değeri):** medyan fark = `-25433.41` TL, Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — $\Delta$ stoksuz gün %95 bootstrap GA):** gözlenen medyan = `-14.00`, GA = `[-15.50, -13.00]` → **H2 desteklenir (üst sınır <= δ; stoksuz gün artışı kabul edilebilir).**

## Senaryo: `lead_1` — Tedarik süresi tüm ham maddelerde L = 1 gün

| Politika | Stoksuz Gün (Medyan [IQR]) | Toplam Maliyet TL (Medyan [IQR]) | Bozulma TL (Medyan [IQR]) | Ort. Stok Değeri TL (Ort.) | Kayıp Talep TL (Ort.) | Karşılama Oranı (Ort.) |
|---|---:|---:|---:|---:|---:|---:|
| P1 | 31.00 [5.75] | 3508.90 [171.73] | 269.01 [195.22] | 52555.03 | 2490.10 | 98.00% |
| P2 | 40.00 [3.00] | 31215.28 [201.22] | 28169.77 [238.34] | 58455.61 | 3329.61 | 97.00% |
| P3 | 42.50 [6.00] | 9039.41 [203.75] | 2522.39 [248.84] | 13937.44 | 2510.15 | 97.00% |

- **H1 (P1 vs P3 — Stoksuz gün):** medyan fark = `-11.00` (IQR `5.00`), Wilcoxon $p = 1.87817e-06$
- **H1 (P1 vs P3 — Toplam maliyet):** medyan fark = `-5550.60` TL (IQR `207.77`), Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — Bozulma değeri):** medyan fark = `-27875.07` TL, Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — $\Delta$ stoksuz gün %95 bootstrap GA):** gözlenen medyan = `-11.00`, GA = `[-12.00, -10.00]` → **H2 desteklenir (üst sınır <= δ; stoksuz gün artışı kabul edilebilir).**

## Senaryo: `lead_2` — Tedarik süresi tüm ham maddelerde L = 2 gün

| Politika | Stoksuz Gün (Medyan [IQR]) | Toplam Maliyet TL (Medyan [IQR]) | Bozulma TL (Medyan [IQR]) | Ort. Stok Değeri TL (Ort.) | Kayıp Talep TL (Ort.) | Karşılama Oranı (Ort.) |
|---|---:|---:|---:|---:|---:|---:|
| P1 | 38.00 [4.50] | 3435.37 [158.89] | 216.72 [169.15] | 52022.12 | 4050.97 | 96.00% |
| P2 | 53.50 [4.00] | 25135.45 [240.03] | 22212.70 [223.95] | 57249.05 | 5187.14 | 95.00% |
| P3 | 50.00 [4.75] | 8545.19 [183.71] | 2005.47 [171.07] | 14312.78 | 4127.01 | 96.00% |

- **H1 (P1 vs P3 — Stoksuz gün):** medyan fark = `-11.50` (IQR `4.75`), Wilcoxon $p = 1.68267e-06$
- **H1 (P1 vs P3 — Toplam maliyet):** medyan fark = `-5080.46` TL (IQR `93.04`), Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — Bozulma değeri):** medyan fark = `-21962.38` TL, Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — $\Delta$ stoksuz gün %95 bootstrap GA):** gözlenen medyan = `-16.00`, GA = `[-16.00, -15.00]` → **H2 desteklenir (üst sınır <= δ; stoksuz gün artışı kabul edilebilir).**

## Senaryo: `lead_4` — Tedarik süresi tüm ham maddelerde L = 4 gün

| Politika | Stoksuz Gün (Medyan [IQR]) | Toplam Maliyet TL (Medyan [IQR]) | Bozulma TL (Medyan [IQR]) | Ort. Stok Değeri TL (Ort.) | Kayıp Talep TL (Ort.) | Karşılama Oranı (Ort.) |
|---|---:|---:|---:|---:|---:|---:|
| P1 | 65.00 [5.00] | 3498.43 [139.25] | 274.05 [112.92] | 49669.99 | 8505.35 | 92.00% |
| P2 | 85.00 [5.75] | 19155.01 [209.94] | 16371.90 [231.71] | 53848.39 | 10053.92 | 90.00% |
| P3 | 79.00 [6.50] | 8706.68 [190.99] | 2089.65 [210.73] | 15138.25 | 9265.54 | 91.00% |

- **H1 (P1 vs P3 — Stoksuz gün):** medyan fark = `-14.50` (IQR `5.50`), Wilcoxon $p = 1.70192e-06$
- **H1 (P1 vs P3 — Toplam maliyet):** medyan fark = `-5230.88` TL (IQR `215.50`), Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — Bozulma değeri):** medyan fark = `-16108.10` TL, Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — $\Delta$ stoksuz gün %95 bootstrap GA):** gözlenen medyan = `-20.50`, GA = `[-22.00, -18.00]` → **H2 desteklenir (üst sınır <= δ; stoksuz gün artışı kabul edilebilir).**

## Senaryo: `waste_050` — Fire oranları %50 azaltılmış (×0.5)

| Politika | Stoksuz Gün (Medyan [IQR]) | Toplam Maliyet TL (Medyan [IQR]) | Bozulma TL (Medyan [IQR]) | Ort. Stok Değeri TL (Ort.) | Kayıp Talep TL (Ort.) | Karşılama Oranı (Ort.) |
|---|---:|---:|---:|---:|---:|---:|
| P1 | 36.50 [5.50] | 3487.92 [170.86] | 250.41 [195.50] | 51519.05 | 4789.95 | 95.00% |
| P2 | 49.50 [4.50] | 28528.26 [199.00] | 25557.00 [191.69] | 57211.89 | 5694.99 | 94.00% |
| P3 | 49.00 [4.75] | 9191.60 [234.85] | 2580.49 [239.80] | 14491.18 | 5060.46 | 95.00% |

- **H1 (P1 vs P3 — Stoksuz gün):** medyan fark = `-13.00` (IQR `6.00`), Wilcoxon $p = 1.6912e-06$
- **H1 (P1 vs P3 — Toplam maliyet):** medyan fark = `-5724.36` TL (IQR `216.10`), Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — Bozulma değeri):** medyan fark = `-25266.66` TL, Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — $\Delta$ stoksuz gün %95 bootstrap GA):** gözlenen medyan = `-13.00`, GA = `[-14.00, -11.00]` → **H2 desteklenir (üst sınır <= δ; stoksuz gün artışı kabul edilebilir).**

## Senaryo: `waste_150` — Fire oranları %50 artırılmış (×1.5)

| Politika | Stoksuz Gün (Medyan [IQR]) | Toplam Maliyet TL (Medyan [IQR]) | Bozulma TL (Medyan [IQR]) | Ort. Stok Değeri TL (Ort.) | Kayıp Talep TL (Ort.) | Karşılama Oranı (Ort.) |
|---|---:|---:|---:|---:|---:|---:|
| P1 | 37.50 [4.75] | 3504.79 [158.44] | 260.09 [204.51] | 52151.50 | 4993.31 | 95.00% |
| P2 | 50.50 [5.00] | 28938.65 [208.83] | 25954.48 [200.34] | 57782.89 | 5933.17 | 94.00% |
| P3 | 50.00 [5.00] | 9313.79 [232.62] | 2683.57 [250.11] | 14812.26 | 5295.18 | 95.00% |

- **H1 (P1 vs P3 — Stoksuz gün):** medyan fark = `-13.00` (IQR `5.00`), Wilcoxon $p = 1.69762e-06$
- **H1 (P1 vs P3 — Toplam maliyet):** medyan fark = `-5835.99` TL (IQR `241.40`), Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — Bozulma değeri):** medyan fark = `-25654.63` TL, Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — $\Delta$ stoksuz gün %95 bootstrap GA):** gözlenen medyan = `-13.00`, GA = `[-14.00, -11.00]` → **H2 desteklenir (üst sınır <= δ; stoksuz gün artışı kabul edilebilir).**

## Senaryo: `realized_cv` — Varsayılan CV=0.25 yerine gerçekleşen CV_j ile güvenlik stoğu

| Politika | Stoksuz Gün (Medyan [IQR]) | Toplam Maliyet TL (Medyan [IQR]) | Bozulma TL (Medyan [IQR]) | Ort. Stok Değeri TL (Ort.) | Kayıp Talep TL (Ort.) | Karşılama Oranı (Ort.) |
|---|---:|---:|---:|---:|---:|---:|
| P1 | 35.00 [4.50] | 3717.02 [202.41] | 423.24 [261.43] | 52142.92 | 4929.51 | 95.00% |
| P2 | 49.00 [4.00] | 28733.08 [222.34] | 25753.31 [195.92] | 57792.99 | 5865.19 | 94.00% |
| P3 | 46.50 [4.00] | 9663.23 [222.53] | 2968.95 [244.84] | 14960.70 | 5087.71 | 95.00% |

- **H1 (P1 vs P3 — Stoksuz gün):** medyan fark = `-12.50` (IQR `4.00`), Wilcoxon $p = 1.6416e-06$
- **H1 (P1 vs P3 — Toplam maliyet):** medyan fark = `-5892.76` TL (IQR `224.44`), Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — Bozulma değeri):** medyan fark = `-25324.07` TL, Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — $\Delta$ stoksuz gün %95 bootstrap GA):** gözlenen medyan = `-14.00`, GA = `[-15.00, -12.00]` → **H2 desteklenir (üst sınır <= δ; stoksuz gün artışı kabul edilebilir).**

## Senaryo: `aged_initial` — Başlangıç partileri raf ömrünün yarısını doldurmuş

| Politika | Stoksuz Gün (Medyan [IQR]) | Toplam Maliyet TL (Medyan [IQR]) | Bozulma TL (Medyan [IQR]) | Ort. Stok Değeri TL (Ort.) | Kayıp Talep TL (Ort.) | Karşılama Oranı (Ort.) |
|---|---:|---:|---:|---:|---:|---:|
| P1 | 37.00 [4.75] | 3506.05 [152.37] | 257.66 [187.80] | 51873.22 | 4896.71 | 95.00% |
| P2 | 51.00 [5.75] | 28730.60 [205.86] | 25756.20 [193.92] | 57536.48 | 5818.83 | 94.00% |
| P3 | 49.50 [4.75] | 9244.83 [226.17] | 2631.02 [241.74] | 14649.77 | 5180.15 | 95.00% |

- **H1 (P1 vs P3 — Stoksuz gün):** medyan fark = `-13.00` (IQR `5.50`), Wilcoxon $p = 1.70084e-06$
- **H1 (P1 vs P3 — Toplam maliyet):** medyan fark = `-5780.21` TL (IQR `227.10`), Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — Bozulma değeri):** medyan fark = `-25458.30` TL, Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — $\Delta$ stoksuz gün %95 bootstrap GA):** gözlenen medyan = `-13.00`, GA = `[-14.00, -11.00]` → **H2 desteklenir (üst sınır <= δ; stoksuz gün artışı kabul edilebilir).**

## Senaryo: `weekend_12` — Hafta sonu çarpanı 1.2

| Politika | Stoksuz Gün (Medyan [IQR]) | Toplam Maliyet TL (Medyan [IQR]) | Bozulma TL (Medyan [IQR]) | Ort. Stok Değeri TL (Ort.) | Kayıp Talep TL (Ort.) | Karşılama Oranı (Ort.) |
|---|---:|---:|---:|---:|---:|---:|
| P1 | 37.00 [3.00] | 3486.69 [166.25] | 266.40 [181.87] | 52056.11 | 5142.66 | 95.00% |
| P2 | 50.00 [3.75] | 28793.97 [181.64] | 25813.02 [165.53] | 57722.83 | 6073.92 | 94.00% |
| P3 | 52.00 [5.75] | 9340.22 [193.53] | 2683.03 [171.96] | 14496.73 | 5757.05 | 94.00% |

- **H1 (P1 vs P3 — Stoksuz gün):** medyan fark = `-13.50` (IQR `6.00`), Wilcoxon $p = 1.69548e-06$
- **H1 (P1 vs P3 — Toplam maliyet):** medyan fark = `-5816.71` TL (IQR `224.15`), Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — Bozulma değeri):** medyan fark = `-25529.79` TL, Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — $\Delta$ stoksuz gün %95 bootstrap GA):** gözlenen medyan = `-13.00`, GA = `[-14.00, -12.00]` → **H2 desteklenir (üst sınır <= δ; stoksuz gün artışı kabul edilebilir).**

## Senaryo: `weekend_16` — Hafta sonu çarpanı 1.6

| Politika | Stoksuz Gün (Medyan [IQR]) | Toplam Maliyet TL (Medyan [IQR]) | Bozulma TL (Medyan [IQR]) | Ort. Stok Değeri TL (Ort.) | Kayıp Talep TL (Ort.) | Karşılama Oranı (Ort.) |
|---|---:|---:|---:|---:|---:|---:|
| P1 | 38.00 [4.00] | 3505.62 [78.15] | 263.58 [75.16] | 51732.73 | 4694.17 | 95.00% |
| P2 | 49.00 [4.00] | 28643.42 [241.88] | 25654.49 [269.74] | 57392.46 | 5440.01 | 95.00% |
| P3 | 48.00 [3.00] | 9191.46 [157.43] | 2513.86 [195.45] | 14724.43 | 4611.27 | 95.00% |

- **H1 (P1 vs P3 — Stoksuz gün):** medyan fark = `-12.00` (IQR `5.00`), Wilcoxon $p = 1.69013e-06$
- **H1 (P1 vs P3 — Toplam maliyet):** medyan fark = `-5696.79` TL (IQR `224.64`), Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — Bozulma değeri):** medyan fark = `-25375.95` TL, Wilcoxon $p = 1.86265e-09$
- **H2 (P1 vs P2 — $\Delta$ stoksuz gün %95 bootstrap GA):** gözlenen medyan = `-11.50`, GA = `[-13.00, -10.00]` → **H2 desteklenir (üst sınır <= δ; stoksuz gün artışı kabul edilebilir).**

## Gerçekleşen CV Değerleri (30×30 = 900 Ham Madde-Günü Havuzu)

| Kod | Ham Madde | Planlanan $\bar{d}$ | Gerçekleşen Ort. | Gerçekleşen Std | Varsayılan CV | Gerçekleşen CV |
|---|---|---:|---:|---:|---:|---:|
| H01 | Süt (UHT) | 8857.14 | 8786.61 | 1973.92 | 0.25 | 0.2247 |
| H02 | Su | 6515.15 | 6440.76 | 1486.52 | 0.25 | 0.2308 |
| H03 | Espresso kahve çekirdeği | 1028.57 | 1015.24 | 208.82 | 0.25 | 0.2057 |
| H04 | Filtre kahve | 110.20 | 111.84 | 47.93 | 0.25 | 0.4285 |
| H05 | Çay | 45.92 | 45.02 | 13.43 | 0.25 | 0.2983 |
| H06 | Çikolata sosu | 82.47 | 83.07 | 43.15 | 0.25 | 0.5194 |
| H07 | Toz şeker | 531.31 | 529.26 | 143.67 | 0.25 | 0.2715 |
| H08 | Beyaz çikolata sosu | 61.86 | 63.16 | 44.11 | 0.25 | 0.6983 |
| H09 | Karamel sosu | 51.55 | 51.29 | 24.72 | 0.25 | 0.4819 |
| H10 | Krem peynir | 412.37 | 409.07 | 202.29 | 0.25 | 0.4945 |
| H11 | Bisküvi | 102.04 | 101.22 | 50.06 | 0.25 | 0.4945 |
| H12 | Tereyağı | 569.39 | 570.03 | 147.15 | 0.25 | 0.2582 |
| H13 | Un | 413.13 | 412.41 | 121.19 | 0.25 | 0.2938 |
| H14 | Yumurta | 501.03 | 499.80 | 147.17 | 0.25 | 0.2945 |
| H15 | Krema | 180.41 | 178.97 | 88.50 | 0.25 | 0.4945 |
| H16 | Vanilya | 11.62 | 11.55 | 3.55 | 0.25 | 0.3073 |
| H17 | Çikolata parçacıkları | 204.08 | 204.34 | 78.89 | 0.25 | 0.3861 |
| H18 | Bitter çikolata | 362.24 | 360.81 | 132.00 | 0.25 | 0.3659 |
| H19 | Kakao | 37.76 | 37.47 | 13.82 | 0.25 | 0.3689 |
| H20 | Tost ekmeği | 833.33 | 850.65 | 291.47 | 0.25 | 0.3426 |
| H21 | Tuz | 4.04 | 4.05 | 1.56 | 0.25 | 0.3861 |
| H22 | Kabartma tozu | 6.53 | 6.54 | 2.52 | 0.25 | 0.3861 |
| H23 | Sucuk | 206.19 | 210.47 | 72.12 | 0.25 | 0.3426 |
| H24 | Bardak + kapak + kılıf | 77.78 | 76.84 | 14.85 | 0.25 | 0.1932 |

