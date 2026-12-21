import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Bar, CartesianGrid, Cell, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, type PriceScenarioResult } from "../api/endpoints";
import { DataTable } from "../components/DataTable";
import { Badge, Button, Card, ErrorBanner, Field, Loading, PageHeader, StatCard } from "../components/ui";
import { money, parsePercentInput, pct, qty, unitPrice } from "../lib/format";

const CLASS_COLOR: Record<string, string> = { A: "#b4442e", B: "#c98a1b", C: "#4f7c5a" };

function AbcSection() {
  const q = useQuery({ queryKey: ["abc"], queryFn: api.abc });
  if (q.isLoading) return <Loading />;
  if (q.error) return <ErrorBanner error={q.error} onRetry={() => q.refetch()} />;
  const d = q.data!;
  const counts = d.counts as Record<string, number>;
  const valueBy = (c: string) => d.items.filter((i) => i.abc_class === c).reduce((s, i) => s + i.annual_value, 0);
  return (
    <>
      <div className="stats">
        {["A", "B", "C"].map((c) => (
          <StatCard
            key={c}
            label={`${c} sınıfı · ${counts[c] ?? 0} kalem`}
            value={pct(d.total_annual_value ? valueBy(c) / d.total_annual_value : 0, 1)}
            hint={`Yıllık değerin payı · ${money(valueBy(c))}`}
            tone={c === "A" ? "danger" : c === "B" ? "warn" : "ok"}
          />
        ))}
        <StatCard label="Toplam yıllık tüketim değeri" value={money(d.total_annual_value)} />
      </div>
      <Card title="Pareto grafiği">
        <div className="chart" role="img" aria-label="Ham maddelerin yıllık tüketim değeri ve kümülatif payı">
          <ResponsiveContainer width="100%" height={320}>
            <ComposedChart data={d.pareto} margin={{ top: 10, right: 16, bottom: 40, left: 8 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e7e0d8" />
              <XAxis dataKey="code" angle={-45} textAnchor="end" interval={0} tick={{ fontSize: 11 }} />
              <YAxis yAxisId="v" tickFormatter={(v: number) => `${Math.round(v / 1000)}k`} tick={{ fontSize: 11 }} label={{ value: "Yıllık değer (TL)", angle: -90, position: "insideLeft", fontSize: 11 }} />
              <YAxis yAxisId="c" orientation="right" domain={[0, 1]} tickFormatter={(v: number) => `%${Math.round(v * 100)}`} tick={{ fontSize: 11 }} />
              <Tooltip
                formatter={(v: number, name: string) => (name === "cumulative_share" ? [pct(v, 1), "Kümülatif pay"] : [money(v), "Yıllık değer"])}
                labelFormatter={(code: string) => d.pareto.find((p) => p.code === code)?.name ?? code}
              />
              <Bar yAxisId="v" dataKey="annual_value" name="annual_value" isAnimationActive={false}>
                {d.pareto.map((p) => <Cell key={p.code} fill={CLASS_COLOR[p.abc_class] ?? "#999"} />)}
              </Bar>
              <Line yAxisId="c" dataKey="cumulative_share" name="cumulative_share" stroke="#3b2a20" dot={{ r: 2 }} isAnimationActive={false} />
              <ReferenceLine yAxisId="c" y={d.abc_a_limit} stroke="#b4442e" strokeDasharray="4 4" label={{ value: `A sınırı ${pct(d.abc_a_limit, 0)}`, fontSize: 10, position: "insideBottomRight" }} />
              <ReferenceLine yAxisId="c" y={d.abc_b_limit} stroke="#c98a1b" strokeDasharray="4 4" label={{ value: `B sınırı ${pct(d.abc_b_limit, 0)}`, fontSize: 10, position: "insideBottomRight" }} />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
        <p className="small muted">
          Çubuk renkleri sınıfı gösterir (A koyu kırmızı, B sarı, C yeşil); tablodaki “Sınıf” sütunu aynı bilgiyi metin olarak verir. Bir kalem, kendisinden önceki kümülatif pay {pct(d.abc_a_limit, 0)}'in altındaysa A, {pct(d.abc_b_limit, 0)}'in altındaysa B sınıfına atanır.
        </p>
      </Card>
      <Card title="ABC tablosu">
        <DataTable
          compact
          rows={d.items}
          rowKey={(r) => r.ingredient_id}
          columns={[
            { key: "r", header: "Sıra", numeric: true, sortValue: (r) => r.rank, render: (r) => r.rank },
            { key: "n", header: "Ham madde", sortValue: (r) => r.name, render: (r) => `${r.code} · ${r.name}` },
            { key: "d", header: "Yıllık tüketim", numeric: true, render: (r) => qty(r.annual_demand, r.unit) },
            { key: "u", header: "Birim fiyat", numeric: true, render: (r) => unitPrice(r.unit_price) },
            { key: "v", header: "Yıllık değer", numeric: true, sortValue: (r) => r.annual_value, render: (r) => money(r.annual_value) },
            { key: "s", header: "Pay", numeric: true, render: (r) => pct(r.share) },
            { key: "pc", header: "Önceki kümülatif", numeric: true, render: (r) => pct(r.previous_cumulative_share) },
            { key: "c", header: "Kümülatif", numeric: true, render: (r) => pct(r.cumulative_share) },
            { key: "k", header: "Sınıf", sortValue: (r) => r.abc_class, render: (r) => <Badge value={r.abc_class} label={r.abc_class} /> },
          ]}
        />
      </Card>
    </>
  );
}

interface Change {
  key: number;
  ingredient_id: number | "";
  rate: string;
}
let seq = 1;

function ScenarioSection() {
  const ingredients = useQuery({ queryKey: ["ingredients", "active"], queryFn: () => api.listIngredients(true) });
  const [changes, setChanges] = useState<Change[]>([{ key: seq++, ingredient_id: "", rate: "20" }]);
  const [threshold, setThreshold] = useState("60");
  const [onlyAffected, setOnlyAffected] = useState(true);
  const [err, setErr] = useState<string>();
  const [result, setResult] = useState<PriceScenarioResult | null>(null);

  const run = useMutation({ mutationFn: api.priceScenario, onSuccess: setResult });

  const submit = () => {
    const ch = changes.filter((c) => c.ingredient_id !== "");
    if (!ch.length) return setErr("En az bir ham madde seçin.");
    const parsed = ch.map((c) => ({ ingredient_id: c.ingredient_id as number, rate: parsePercentInput(c.rate) }));
    if (parsed.some((p) => p.rate === null || p.rate <= -1)) return setErr("Zam oranlarını yüzde olarak girin (ör. 20).");
    const t = parsePercentInput(threshold);
    if (t === null || t < 0 || t >= 1) return setErr("Eşik %0 ile %100 arasında olmalı.");
    if (new Set(parsed.map((p) => p.ingredient_id)).size !== parsed.length) return setErr("Aynı ham madde iki kez seçilmiş.");
    setErr(undefined);
    run.mutate({ changes: parsed as { ingredient_id: number; rate: number }[], threshold: t, only_affected: onlyAffected });
  };
  const ings = ingredients.data ?? [];
  const codeName = new Map(ings.map((i) => [i.code, i.name]));

  return (
    <>
      <Card title="Senaryo">
        <p className="small muted mt-0">Senaryo yalnızca okuma yapar; gerçek fiyatlar ve veritabanı değişmez.</p>
        {changes.map((c) => (
          <div className="row gap scenario-row" key={c.key}>
            <Field label="Ham madde">
              <select value={c.ingredient_id} onChange={(e) => setChanges((cs) => cs.map((x) => (x.key === c.key ? { ...x, ingredient_id: e.target.value ? Number(e.target.value) : "" } : x)))}>
                <option value="">Seçin…</option>
                {ings.map((i) => <option key={i.id} value={i.id}>{i.code} · {i.name}</option>)}
              </select>
            </Field>
            <Field label="Zam oranı (%)">
              <input inputMode="decimal" value={c.rate} onChange={(e) => setChanges((cs) => cs.map((x) => (x.key === c.key ? { ...x, rate: e.target.value } : x)))} />
            </Field>
            {changes.length > 1 && <button className="icon-btn" aria-label="Kaldır" onClick={() => setChanges((cs) => cs.filter((x) => x.key !== c.key))}>×</button>}
          </div>
        ))}
        <div className="row gap wrap mt">
          <Button variant="secondary" onClick={() => setChanges((cs) => [...cs, { key: seq++, ingredient_id: "", rate: "10" }])}>+ Ham madde ekle</Button>
          <Field label="Kritik marj eşiği (%)">
            <select value={threshold} onChange={(e) => setThreshold(e.target.value)}>
              <option value="60">%60</option>
              <option value="75">%75</option>
              <option value="80">%80</option>
            </select>
          </Field>
          <label className="check">
            <input type="checkbox" checked={onlyAffected} onChange={(e) => setOnlyAffected(e.target.checked)} /> Yalnızca etkilenen ürünler
          </label>
          <Button onClick={submit} disabled={run.isPending}>{run.isPending ? "Hesaplanıyor…" : "Hesapla"}</Button>
        </div>
        {err && <div className="field-error mt">{err}</div>}
        {run.error && <ErrorBanner error={run.error} />}
      </Card>

      {result && (
        <Card title={`Sonuç · eşik ${pct(result.threshold, 0)}`}>
          <div className="row gap wrap mb">
            {result.applied_changes.map((a) => (
              <span key={a.ingredient_id} className="chip">
                {a.ingredient_name}: {unitPrice(a.current_unit_price)} → {unitPrice(a.new_unit_price)} (+{pct(a.rate, 0)})
              </span>
            ))}
          </div>
          <DataTable
            rows={result.items}
            rowKey={(r) => r.code}
            initialSort={{ key: "nm", dir: "asc" }}
            rowClassName={(r) => (r.below_threshold ? "row-danger" : undefined)}
            columns={[
              { key: "n", header: "Ürün", sortValue: (r) => r.name, render: (r) => <>{r.name}{!r.active && <span className="tag">pasif</span>}</> },
              { key: "cc", header: "Mevcut maliyet", numeric: true, render: (r) => money(r.current_cost) },
              { key: "nc", header: "Yeni maliyet", numeric: true, render: (r) => money(r.new_cost) },
              { key: "cm", header: "Mevcut marj", numeric: true, sortValue: (r) => r.current_margin, render: (r) => pct(r.current_margin) },
              { key: "nm", header: "Yeni marj", numeric: true, sortValue: (r) => r.new_margin, render: (r) => pct(r.new_margin) },
              { key: "ch", header: "Değişim", numeric: true, sortValue: (r) => r.change_pp, render: (r) => `${r.change_pp.toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} yp` },
              {
                key: "be",
                header: "Eşiğe indiren zam (x*)",
                numeric: true,
                render: (r) => {
                  const e = Object.entries((r.breakeven_increases ?? {}) as Record<string, number | null>);
                  if (!e.length) return "—";
                  return e.map(([code, v]) => (
                    <div key={code} title={codeName.get(code) ?? code}>
                      {e.length > 1 ? `${code}: ` : ""}
                      {v === null || v === undefined ? "—" : v <= 0 ? "zaten eşik altında" : pct(v, 0)}
                    </div>
                  ));
                },
              },
              { key: "st", header: "Durum", render: (r) => (r.below_threshold ? <span className="text-danger">⚠ Eşik altına düşüyor</span> : "✓ Eşik üstünde") },
            ]}
          />
          <p className="small mt">
            <strong>{result.affected_count}</strong> ürün etkileniyor · <strong className={result.below_count ? "text-danger" : ""}>{result.below_count}</strong> ürün eşiğin altına düşüyor.
          </p>
        </Card>
      )}
    </>
  );
}

export default function AnalysisPage() {
  const [tab, setTab] = useState<"abc" | "scenario">("abc");
  return (
    <>
      <PageHeader title="ABC analizi & zam senaryosu" subtitle="Ham maddeler yıllık tüketim değerine göre sınıflandırılır; zam senaryosu fiyat artışlarının ürün marjlarına etkisini gerçek fiyatları değiştirmeden gösterir." />
      <div className="tabs" role="tablist">
        <button role="tab" aria-selected={tab === "abc"} className={tab === "abc" ? "on" : ""} onClick={() => setTab("abc")}>ABC analizi</button>
        <button role="tab" aria-selected={tab === "scenario"} className={tab === "scenario" ? "on" : ""} onClick={() => setTab("scenario")}>Zam senaryosu</button>
      </div>
      {tab === "abc" ? <AbcSection /> : <ScenarioSection />}
    </>
  );
}
