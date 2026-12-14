# Tez ER Diyagramı (Şekil 2.3) İçin Güncelleme Notları

Bu belge, tez ara raporundaki Şekil 2.3 (Veritabanının varlık-ilişki diyagramı) ve ilgili tablo açıklamalarında (Tablo 3.1) Evla ve Elif tarafından yapılması önerilen güncellemeleri listeler.

## 1. Mevcut Tablolara Eklenen Alanlar

1. **`URUN` (`products`)**
   - `planlanan_gunluk_satis` (`planned_daily_sales`): İlk 14 gün satış verisi birikene kadar günlük ortalama tüketimi ($\bar{d}_j$) hesaplamak ve simülasyon için gerekli planlanan satış hızını ($s_i$) saklamak amacıyla eklendi.
2. **`HAM_MADDE` (`ingredients`)**
   - `paket_miktari` (`package_size`) ve `paket_fiyati` (`package_price`): Ham madde birim fiyatının yuvarlama kaybı olmadan ($980 / 12.000 = 0,0816667$ TL/ml) doğrudan paket fiyatından türetilmesi için eklendi.
   - `aktif` (`active`) ve `olusturma_tarihi` (`created_at`): Pasif kayıt yönetimi ve izlenebilirlik için.
3. **`SATIS` (`sales`) ve `SATIS_KALEMI` (`sale_items`)**
   - `SATIS.kaynak` (`source`: `api` | `import`): Arayüzden girilen satış ile CSV'den aktarılan sentetik satışı ayırt etmek için.
   - `SATIS_KALEMI.birim_maliyet` (`unit_cost`): Satış anındaki porsiyon maliyetinin tarihsel olarak korunması için (fiyatlar sonradan değişse bile geçmiş satış kârlılığı bozulmaz).
4. **`STOK_PARTISI` (`stock_lots`)**
   - `baslangic_miktari` (`initial_quantity`), `birim_maliyet` (`unit_cost`) ve `siparis_onerisi_id` (`purchase_suggestion_id`, nullable FK): Parti başlangıç miktarını, giriş maliyetini ve hangi onaylı sipariş önerisinin mal kabulüyle oluştuğunu izlemek için.
5. **`STOK_HAREKETI` (`stock_movements`)**
   - `not` (`note`): Fire ve sayım düzeltmesi açıklamaları için.
6. **`FIYAT_GECMISI` (`price_history`)**
   - `eski_paket_fiyati`, `yeni_paket_fiyati`, `eski_paket_miktari`, `yeni_paket_miktari`: Paket bazlı fiyat değişimlerinin tam izlenebilmesi için.
7. **`SIPARIS_ONERISI` (`purchase_suggestions`)**
   - `gerekce` (`reason`), `olusturma_rop` (`rop_at_creation`), `olusturma_ip` (`ip_at_creation`), `karar_tarihi` (`decided_at`), `teslim_tarihi` (`received_at`): Öneri gerekçesinin Şekil 2.4'teki gibi gösterilmesi ve karar tarihçesinin tutulması için.
   - **Kısmi Tekillik Kısıtı (Partial Unique Index):** Aynı ham madde için `status IN ('PENDING', 'APPROVED')` durumunda en fazla bir açık öneri bulunabilir.

## 2. Yeni Eklenen Tablolar

1. **`AYARLAR` (`settings`)**
   - `anahtar` (`key` PK), `deger` (`value`, sayısal parametreler), `metin_degeri` (`value_text`, ör. `order_policy`).
   - Tezdeki sabit parametrelerin ($z, h, m_{\min}, k, CV$, ABC sınırları, sipariş politikası) çalışma zamanında güncellenebilmesi için eklendi.
2. **`KARSILANAMAYAN_TALEP` (`unmet_demands`)**
   - `id`, `satis_id` (FK), `ham_madde_id` (FK), `miktar` (`quantity`), `tarih` (`occurred_at`).
   - CSV içe aktarımında stok yetersiz kaldığında karşılanamayan tüketimi kaydetmek ve hareketli ortalama $\bar{d}_j$ hesabında gerçek talebi eksik saymamak için eklendi.
