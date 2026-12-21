import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError } from "../api/client";
import { api, EXPORT_DATASETS, type ImportSalesResult, type Settings, type SettingsUpdate } from "../api/endpoints";
import { Button, Card, ErrorBanner, Field, Loading, PageHeader } from "../components/ui";
import { useToast } from "../components/Toast";
import { parseNumber, qty } from "../lib/format";

/** Ayar alanları: oranlar kullanıcıya yüzde olarak gösterilir. */
const FIELDS: { key: keyof Settings; label: string; percent?: boolean; int?: boolean; hint?: string }[] = [
  { key: "service_level", label: "Servis düzeyi (%)", percent: true },
  { key: "z", label: "z değeri", hint: "Servis düzeyine karşılık gelen standart normal değer" },
  { key: "holding_rate", label: "Yıllık stok tutma oranı (%)", percent: true },
  { key: "critical_margin", label: "Kritik marj eşiği (%)", percent: true },
  { key: "abc_a", label: "ABC A sınırı (%)", percent: true },
  { key: "abc_b", label: "ABC B sınırı (%)", percent: true },
  { key: "vat_rate", label: "KDV oranı (%)", percent: true },
  { key: "cv", label: "Talep değişkenlik katsayısı (CV)" },
  { key: "days_per_year", label: "Yıllık gün sayısı", int: true },
  { key: "review_period_days", label: "Gözden geçirme aralığı R (gün)", int: true },
  { key: "ma_min_days", label: "Hareketli ortalama en az (gün)", int: true },
  { key: "ma_max_days", label: "Hareketli ortalama en çok (gün)", int: true },
];

function SettingsCard() {
  const qc = useQueryClient();
  const toast = useToast();
  const q = useQuery({ queryKey: ["settings"], queryFn: api.getSettings });
  const [f, setF] = useState<Record<string, string>>({});
  useEffect(() => {
    if (q.data) {
      const o: Record<string, string> = {};
      for (const fd of FIELDS) {
        const v = q.data[fd.key] as number;
        o[fd.key] = (fd.percent ? String(+(v * 100).toFixed(4)) : String(v)).replace(".", ",");
      }
      o.order_policy = q.data.order_policy;
      setF(o);
    }
  }, [q.data]);
  const save = useMutation({
    mutationFn: (b: SettingsUpdate) => api.updateSettings(b),
    onSuccess: () => {
      toast("Ayarlar kaydedildi; hesaplamalar yeni parametrelerle yapılacak.");
      qc.invalidateQueries();
    },
  });
  const [errs, setErrs] = useState<Record<string, string>>({});
  if (q.isLoading) return <Loading />;
  if (q.error) return <ErrorBanner error={q.error} />;
  const submit = () => {
    const body: Record<string, unknown> = { order_policy: f.order_policy };
    const e: Record<string, string> = {};
    for (const fd of FIELDS) {
      const v = parseNumber(f[fd.key] ?? "");
      if (v === null) e[fd.key] = "Sayı girin";
      else if (fd.int && !Number.isInteger(v)) e[fd.key] = "Tam sayı olmalı";
      else body[fd.key] = fd.percent ? v / 100 : v;
    }
    setErrs(e);
    if (!Object.keys(e).length) save.mutate(body as SettingsUpdate);
  };
  return (
    <Card title="Model parametreleri" actions={<Button onClick={submit} disabled={save.isPending}>Kaydet</Button>}>
      {save.error && <ErrorBanner error={save.error} />}
      <div className="form-grid three">
        {FIELDS.map((fd) => (
          <Field key={fd.key} label={fd.label} hint={fd.hint} error={errs[fd.key]}>
            <input inputMode="decimal" value={f[fd.key] ?? ""} onChange={(e) => setF({ ...f, [fd.key]: e.target.value })} />
          </Field>
        ))}
        <Field label="Sipariş politikası">
          <select value={f.order_policy ?? ""} onChange={(e) => setF({ ...f, order_policy: e.target.value })}>
            <option value="shelf_life_capped">Raf ömrüyle sınırlı EOQ (P1)</option>
            <option value="eoq">Klasik EOQ (P2)</option>
          </select>
        </Field>
      </div>
    </Card>
  );
}

export default function DataSettingsPage() {
  const qc = useQueryClient();
  const toast = useToast();
  const [file, setFile] = useState<File | null>(null);
  const [imp, setImp] = useState<ImportSalesResult | null>(null);
  const importM = useMutation({
    mutationFn: (fl: File) => api.importSales(fl),
    onSuccess: (r) => {
      setImp(r);
      toast(`${r.sales_created} satış içe aktarıldı.`);
      qc.invalidateQueries();
    },
  });
  const seed = useMutation({
    mutationFn: api.seed,
    onSuccess: (r) => {
      toast(`Örnek veri yüklendi: ${r.ingredients_count} ham madde, ${r.products_count} ürün, ${r.recipe_items_count} reçete satırı.`);
      qc.invalidateQueries();
    },
  });

  return (
    <>
      <PageHeader title="Veri & ayarlar" subtitle="Satış verisini CSV olarak içe aktarın, sonuçları dışa aktarın ve model parametrelerini yönetin." />
      <div className="grid-2">
        <Card title="Satış verisini içe aktar (CSV)">
          <p className="small muted mt-0">
            Zorunlu sütunlar: <code>date, product_code, quantity</code>. Esnek modda çalışır: stok yetmezse satış yine kaydedilir, eksik miktar “karşılanamayan talep” olarak yazılır.
          </p>
          <div className="row gap wrap">
            <input type="file" accept=".csv,text/csv" onChange={(e) => setFile(e.target.files?.[0] ?? null)} aria-label="CSV dosyası" />
            <Button disabled={!file || importM.isPending} onClick={() => file && importM.mutate(file)}>{importM.isPending ? "Aktarılıyor…" : "İçe aktar"}</Button>
          </div>
          {importM.error && <ErrorBanner error={importM.error} />}
          {imp && (
            <div className="alert alert-info mt">
              <div>{imp.rows_processed} satır işlendi · {imp.sales_created} satış · {imp.total_units_sold} adet ürün</div>
              <div>Karşılanamayan talep kaydı: <strong>{imp.unmet_records_count}</strong></div>
              {Object.keys(imp.unmet_by_ingredient as object).length > 0 && (
                <ul className="small">
                  {Object.entries(imp.unmet_by_ingredient as Record<string, number>).map(([k, v]) => <li key={k}>{k}: {qty(v)}</li>)}
                </ul>
              )}
            </div>
          )}
        </Card>

        <Card title="Dışa aktar (CSV)">
          <p className="small muted mt-0">Dosyalar Excel'de Türkçe karakterlerle açılacak biçimde (UTF-8 BOM) iner.</p>
          <div className="export-grid">
            {EXPORT_DATASETS.map((d) => (
              <a key={d.key} className="btn btn-secondary" href={api.exportUrl(d.key)} download>
                ⤓ {d.label}
              </a>
            ))}
          </div>
        </Card>
      </div>

      <SettingsCard />

      <Card title="Demo verisini sıfırla">
        <p className="small mt-0">
          Veritabanını tez örnek veri kümesiyle (24 ham madde, 15 ürün, 65 reçete satırı) bugünün tarihine göre yeniden yükler. <strong>Tüm satış, stok hareketi ve öneriler silinir.</strong>
        </p>
        {seed.error && (seed.error instanceof ApiError && seed.error.code === "FORBIDDEN" ? <div className="alert alert-warn">Bu ortamda yönetim uç noktası kapalı (ALLOW_ADMIN=false).</div> : <ErrorBanner error={seed.error} />)}
        <Button variant="danger" disabled={seed.isPending} onClick={() => window.confirm("Tüm veriler silinip örnek veri yüklenecek. Emin misiniz?") && seed.mutate()}>
          {seed.isPending ? "Yükleniyor…" : "Örnek veriyi yeniden yükle"}
        </Button>
      </Card>
    </>
  );
}
