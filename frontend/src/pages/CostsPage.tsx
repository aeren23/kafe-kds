import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/endpoints";
import { DataTable } from "../components/DataTable";
import { Card, ErrorBanner, Loading, PageHeader, StatCard } from "../components/ui";
import { money, pct } from "../lib/format";

const THRESHOLDS = [0.6, 0.75, 0.8];

export default function CostsPage() {
  const [threshold, setThreshold] = useState<number | undefined>(undefined);
  const q = useQuery({ queryKey: ["costs", threshold], queryFn: () => api.productCosts(threshold) });
  if (q.isLoading) return <Loading />;
  if (q.error) return <ErrorBanner error={q.error} onRetry={() => q.refetch()} />;
  const d = q.data!;
  const withRecipe = d.items.filter((i) => i.has_recipe);
  const below = withRecipe.filter((i) => i.below_threshold);
  const avg = withRecipe.length ? withRecipe.reduce((s, i) => s + i.margin, 0) / withRecipe.length : 0;
  const lowest = withRecipe.reduce<(typeof withRecipe)[number] | null>((m, i) => (!m || i.margin < m.margin ? i : m), null);

  return (
    <>
      <PageHeader
        title="Maliyet & marj"
        subtitle="Maliyetler güncel ham madde fiyatlarıyla reçeteden hesaplanır. Marj, KDV hariç net satış fiyatı üzerindendir (yalnızca ham madde ve ambalaj)."
        actions={
          <div className="seg" role="group" aria-label="Kritik marj eşiği">
            <span className="small muted">Eşik:</span>
            {THRESHOLDS.map((t) => (
              <button key={t} className={(threshold ?? d.threshold) === t ? "on" : ""} onClick={() => setThreshold(t)}>
                {pct(t, 0)}
              </button>
            ))}
          </div>
        }
      />
      <div className="stats">
        <StatCard label="Eşik altındaki ürün" value={below.length} tone={below.length ? "danger" : "ok"} hint={`Eşik ${pct(d.threshold, 0)}`} />
        <StatCard label="Ortalama marj" value={pct(avg)} />
        <StatCard label="En düşük marj" value={lowest ? pct(lowest.margin) : "—"} hint={lowest?.name} tone="info" />
        <StatCard label="Reçetesiz ürün" value={d.items.length - withRecipe.length} tone={d.items.length - withRecipe.length ? "warn" : "neutral"} />
      </div>
      <Card title="Ürün maliyetleri">
        <DataTable
          rows={d.items}
          rowKey={(r) => r.id}
          initialSort={{ key: "margin", dir: "asc" }}
          rowClassName={(r) => (r.below_threshold ? "row-danger" : r.active ? undefined : "row-muted")}
          columns={[
            { key: "code", header: "Kod", sortValue: (r) => r.code, render: (r) => r.code },
            { key: "name", header: "Ürün", sortValue: (r) => r.name, render: (r) => <Link to={`/urunler/${r.id}`}>{r.name}</Link> },
            { key: "menu", header: "Menü fiyatı", numeric: true, sortValue: (r) => r.menu_price, render: (r) => money(r.menu_price) },
            { key: "net", header: "Net fiyat", numeric: true, sortValue: (r) => r.net_price, render: (r) => money(r.net_price) },
            { key: "cost", header: "Maliyet", numeric: true, sortValue: (r) => r.cost, render: (r) => (r.has_recipe ? money(r.cost) : "—") },
            {
              key: "margin",
              header: "Marj",
              numeric: true,
              sortValue: (r) => (r.has_recipe ? r.margin : null),
              render: (r) =>
                r.has_recipe ? (
                  <span className="margin-cell">
                    <span className="bar" aria-hidden="true">
                      <span style={{ width: `${Math.max(0, Math.min(1, r.margin)) * 100}%` }} className={r.below_threshold ? "bar-danger" : ""} />
                      <span className="bar-mark" style={{ left: `${d.threshold * 100}%` }} />
                    </span>
                    {pct(r.margin)}
                  </span>
                ) : (
                  <Link to={`/urunler/${r.id}`} className="text-warn">Reçete tanımla</Link>
                ),
            },
            { key: "st", header: "Durum", render: (r) => (!r.has_recipe ? "—" : r.below_threshold ? <span className="text-danger">⚠ Eşik altında</span> : "✓ Eşik üstünde") },
          ]}
        />
      </Card>
    </>
  );
}
