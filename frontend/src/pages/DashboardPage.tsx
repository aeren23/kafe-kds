import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api, type ProductCost, type StockStatus, type Suggestion } from "../api/endpoints";
import { DataTable } from "../components/DataTable";
import { Badge, Button, Card, Empty, ErrorBanner, Loading, PageHeader, StatCard } from "../components/ui";
import { useToast } from "../components/Toast";
import { date, days, money, pct, qty, todayIso } from "../lib/format";
import { LatteArt } from "../components/LatteArt";
import { useMemo } from "react";

export default function DashboardPage() {
  const qc = useQueryClient();
  const toast = useToast();
  const q = useQuery({ queryKey: ["dashboard"], queryFn: () => api.dashboard() });
  const costs = useQuery({ queryKey: ["costs", undefined], queryFn: () => api.productCosts() });
  const today = todayIso();
  const todaySales = useQuery({ queryKey: ["sales", "today", today], queryFn: () => api.listSales({ from: today, to: today, limit: 1000 }) });
  const evaluate = useMutation({
    mutationFn: api.evaluateSuggestions,
    onSuccess: (r) => {
      toast(r.created_count ? `${r.created_count} yeni sipariş önerisi oluşturuldu.` : "Yeni öneri gerekmiyor.", r.created_count ? "ok" : "info");
      qc.invalidateQueries();
    },
    onError: (e) => toast((e as Error).message, "danger"),
  });
  const best = useMemo(() => {
    const tally = new Map<string, { name: string; qty: number }>();
    for (const s of todaySales.data ?? [])
      for (const i of s.items) {
        const t = tally.get(i.product_code) ?? { name: i.product_name, qty: 0 };
        t.qty += i.quantity;
        tally.set(i.product_code, t);
      }
    let top: { code: string; name: string; qty: number } | null = null;
    for (const [code, t] of tally) if (!top || t.qty > top.qty) top = { code, ...t };
    if (!top) return null;
    return { ...top, cost: costs.data?.items.find((p) => p.code === top!.code) };
  }, [todaySales.data, costs.data]);

  const decide = useMutation({
    mutationFn: (v: { s: Suggestion; decision: "approve" | "reject" }) => api.decideSuggestion(v.s.id, v.decision),
    onSuccess: (s) => {
      toast(`${s.ingredient_name}: öneri ${s.status === "APPROVED" ? "onaylandı" : "reddedildi"}.`);
      qc.invalidateQueries();
    },
    onError: (e) => toast((e as Error).message, "danger"),
  });

  if (q.isLoading) return <Loading />;
  if (q.error) return <ErrorBanner error={q.error} onRetry={() => q.refetch()} />;
  const d = q.data!;
  const c = d.counts;
  const alerts: StockStatus[] = d.stock_alerts;
  const lowest = costs.data?.items.filter((i) => i.has_recipe && i.active).reduce<ProductCost | null>((m, i) => (!m || i.margin < m.margin ? i : m), null);
  const hour = new Date().getHours();
  const greet = hour < 12 ? "Günaydın" : hour < 18 ? "İyi günler" : "İyi akşamlar";
  const headline = c.critical > 0 ? `${greet}, bugün ${c.critical} ham madde kritik` : c.reorder > 0 ? `${greet}, ${c.reorder} ham madde için sipariş zamanı` : `${greet}, stoklar yolunda`;
  const longDate = new Intl.DateTimeFormat("tr-TR", { weekday: "long", day: "numeric", month: "long", year: "numeric" }).format(new Date(d.as_of + "T12:00:00"));

  return (
    <>
      <PageHeader
        eyebrow={longDate}
        title={headline}
        actions={
          <Button onClick={() => evaluate.mutate()} disabled={evaluate.isPending}>
            {evaluate.isPending ? "Taranıyor…" : "Stokları tara"}
          </Button>
        }
      />
      <div className="stats">
        <StatCard label="Kritik stok" value={c.critical} tone={c.critical ? "danger" : "ok"} hint="karşılama ≤ tedarik süresi" />
        <StatCard label="Sipariş verilmeli" value={c.reorder} tone={c.reorder ? "warn" : "ok"} hint={c.pending_suggestions ? `${c.pending_suggestions} öneri onay bekliyor` : "IP ≤ ROP"} />
        <StatCard
          label="En düşük marj"
          value={lowest ? pct(lowest.margin, 1) : "—"}
          tone={lowest?.below_threshold ? "danger" : "neutral"}
          hint={lowest ? `${lowest.name} · eşik ${pct(d.threshold, 0)}` : undefined}
        />
        <StatCard label="Bugünkü ciro" value={money(c.today_revenue).replace(",00", "")} hint={`${todaySales.data?.length ?? 0} satış · ${c.today_sales_units} ürün`} />
      </div>

      <div className="grid-2">
        <Card title="Stok uyarıları" actions={<Link to="/stok">Tüm stok →</Link>}>
          <DataTable
            compact
            rows={alerts}
            rowKey={(r) => r.ingredient_id}
            empty="Uyarı gerektiren stok yok."
            columns={[
              { key: "name", header: "Ham madde", render: (r) => `${r.code} · ${r.name}` },
              { key: "on_hand", header: "Stok", numeric: true, render: (r) => qty(r.on_hand, r.unit) },
              { key: "rop", header: "ROP", numeric: true, render: (r) => qty(r.rop, r.unit) },
              { key: "cov", header: "Karşılama", numeric: true, render: (r) => days(r.coverage_days) },
              { key: "status", header: "Durum", render: (r) => <Badge value={r.status} /> },
            ]}
          />
        </Card>

        <div className="stack">
          <section className="spotlight">
            <LatteArt size={104} dark />
            {best ? (
              <div>
                <p className="eyebrow">Bugünün en çok satanı</p>
                <div className="spotlight-title">{best.name} · {best.qty} adet</div>
                {best.cost && <div className="spotlight-sub">Porsiyon maliyeti {money(best.cost.cost)} · marj {pct(best.cost.margin)}</div>}
              </div>
            ) : (
              <div>
                <p className="eyebrow">Bugünün en çok satanı</p>
                <div className="spotlight-title">Henüz satış yok</div>
                <div className="spotlight-sub">İlk siparişi <Link to="/satis" style={{ color: "#f6ead9", textDecoration: "underline" }}>Satış girişi</Link> ekranından kaydedin.</div>
              </div>
            )}
          </section>
          <Card title="Bekleyen sipariş önerileri" actions={<Link to="/siparis-onerileri">Tümü →</Link>}>
            {d.pending_suggestions.length === 0 ? (
              <Empty>
                Bekleyen öneri yok. Stok durumunu tarayıp öneri üretmek için <Link to="/siparis-onerileri">Sipariş Önerileri</Link> ekranını kullanın.
              </Empty>
            ) : (
              <ul className="sugg-list">
                {d.pending_suggestions.slice(0, 5).map((r) => (
                  <li key={r.id}>
                    <div className="sugg-text">
                      <strong>{r.ingredient_name} · {qty(r.quantity, r.unit)}</strong>
                      <span>IP {qty(r.ip_at_creation)} ≤ ROP {qty(r.rop_at_creation)}</span>
                    </div>
                    <Button disabled={decide.isPending} onClick={() => decide.mutate({ s: r, decision: "approve" })}>Onayla</Button>
                    <Button variant="secondary" disabled={decide.isPending} onClick={() => decide.mutate({ s: r, decision: "reject" })}>Reddet</Button>
                  </li>
                ))}
                {d.pending_suggestions.length > 5 && (
                  <li className="more"><Link to="/siparis-onerileri">ve {d.pending_suggestions.length - 5} öneri daha →</Link></li>
                )}
              </ul>
            )}
          </Card>

          <Card title="Marj uyarıları" actions={<Link to="/maliyet">Maliyet & Marj →</Link>}>
            {d.margin_warnings.length === 0 ? (
              <Empty>Kritik eşiğin ({pct(d.threshold, 0)}) altında marjı olan ürün yok.</Empty>
            ) : (
              <DataTable
                compact
                rows={d.margin_warnings}
                rowKey={(r) => r.id}
                columns={[
                  { key: "n", header: "Ürün", render: (r) => r.name },
                  { key: "c", header: "Maliyet", numeric: true, render: (r) => money(r.cost) },
                  { key: "m", header: "Marj", numeric: true, render: (r) => <span className="text-danger">⚠ {pct(r.margin)}</span> },
                ]}
              />
            )}
          </Card>

          <Card title="Son kullanma tarihi yaklaşan partiler">
            {d.expiring_lots.length === 0 ? (
              <Empty>Önümüzdeki 2 gün içinde son kullanma tarihi dolacak parti yok.</Empty>
            ) : (
              <DataTable
                compact
                rows={d.expiring_lots}
                rowKey={(r) => r.lot_id}
                columns={[
                  { key: "n", header: "Ham madde", render: (r) => r.ingredient_name },
                  { key: "q", header: "Kalan", numeric: true, render: (r) => qty(r.remaining_quantity, r.unit) },
                  { key: "e", header: "SKT", render: (r) => date(r.expiry_date) },
                  { key: "d", header: "Kalan gün", numeric: true, render: (r) => r.days_remaining },
                ]}
              />
            )}
          </Card>
        </div>
      </div>
    </>
  );
}
