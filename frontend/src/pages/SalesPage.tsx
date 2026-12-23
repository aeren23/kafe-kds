import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Product, type SaleResult } from "../api/endpoints";
import { DataTable } from "../components/DataTable";
import { Button, Card, Empty, ErrorBanner, Loading, PageHeader } from "../components/ui";
import { useToast } from "../components/Toast";
import { LatteArt } from "../components/LatteArt";
import { date, money, qty } from "../lib/format";

type Cart = Record<number, number>;

export default function SalesPage() {
  const qc = useQueryClient();
  const toast = useToast();
  const products = useQuery({ queryKey: ["products", "active"], queryFn: () => api.listProducts(true) });
  const recent = useQuery({ queryKey: ["sales", "recent"], queryFn: () => api.listSales({ limit: 10 }) });
  const [cart, setCart] = useState<Cart>({});
  const [last, setLast] = useState<SaleResult | null>(null);

  const byId = useMemo(() => new Map((products.data ?? []).map((p) => [p.id, p])), [products.data]);
  const lines = Object.entries(cart)
    .map(([id, q]) => ({ p: byId.get(Number(id)), q }))
    .filter((l): l is { p: Product; q: number } => !!l.p && l.q > 0);
  const total = lines.reduce((s, l) => s + l.p.menu_price * l.q, 0);

  const add = (id: number, d = 1) => setCart((c) => ({ ...c, [id]: Math.max(0, (c[id] ?? 0) + d) }));

  const sale = useMutation({
    mutationFn: () => api.createSale(lines.map((l) => ({ product_id: l.p.id, quantity: l.q }))),
    onSuccess: (r) => {
      setLast(r);
      setCart({});
      toast(`Satış #${r.sale_id} kaydedildi · ${money(r.total_amount)}`);
      if (r.new_suggestions.length) toast(`${r.new_suggestions.length} yeni sipariş önerisi oluştu.`, "info");
      qc.invalidateQueries();
    },
  });

  if (products.isLoading) return <Loading />;
  if (products.error) return <ErrorBanner error={products.error} onRetry={() => products.refetch()} />;

  return (
    <>
      <PageHeader title="Satış girişi" subtitle="Ürünleri sepete ekleyin; satış kaydedilince reçetedeki ham maddeler fire dahil, tek işlemde stoktan düşülür." />
      <div className="grid-sales">
        <Card title="Ürünler">
          <div className="product-grid">
            {(products.data ?? []).map((p) => (
              <button key={p.id} className={`product-btn ${cart[p.id] ? "in-cart" : ""}`} onClick={() => add(p.id)}>
                <span className="product-name">{p.name}</span>
                <span className="product-price">{money(p.menu_price)}</span>
                {cart[p.id] ? <span className="product-count">{cart[p.id]}</span> : null}
              </button>
            ))}
          </div>
        </Card>

        <div className="stack">
          <Card title="Sepet" actions={lines.length > 0 && <Button variant="ghost" onClick={() => setCart({})}>Temizle</Button>}>
            {lines.length === 0 ? (
              <div className="empty-cup"><LatteArt size={56} handle={false} /><Empty>Sepet boş. Soldan ürün seçin.</Empty></div>
            ) : (
              <ul className="cart">
                {lines.map((l) => (
                  <li key={l.p.id}>
                    <div className="row gap-s">
                      <button className="icon-btn" aria-label={`${l.p.name} azalt`} onClick={() => add(l.p.id, -1)}>−</button>
                      <span className="cart-q">{l.q}</span>
                      <button className="icon-btn" aria-label={`${l.p.name} artır`} onClick={() => add(l.p.id, 1)}>+</button>
                      <span>{l.p.name}</span>
                    </div>
                    <span>{money(l.p.menu_price * l.q)}</span>
                  </li>
                ))}
                <li className="cart-total">
                  <span>Toplam (KDV dahil)</span>
                  <span>{money(total)}</span>
                </li>
              </ul>
            )}
            {sale.error && <ErrorBanner error={sale.error} />}
            <Button className="btn btn-primary btn-block" disabled={lines.length === 0 || sale.isPending} onClick={() => sale.mutate()}>
              {sale.isPending ? "Kaydediliyor…" : "Satışı kaydet"}
            </Button>
          </Card>

          {last && (
            <Card title={`Son satış #${last.sale_id} · stoktan düşülenler`}>
              <DataTable
                compact
                rows={last.deductions}
                rowKey={(r) => r.ingredient_id}
                columns={[
                  { key: "n", header: "Ham madde", render: (r) => `${r.ingredient_code} · ${r.ingredient_name}` },
                  { key: "q", header: "Düşülen", numeric: true, render: (r) => qty(r.quantity, r.unit) },
                ]}
              />
              {last.new_suggestions.length > 0 && (
                <div className="alert alert-info mt">
                  <strong>Yeni sipariş önerisi:</strong>{" "}
                  {last.new_suggestions.map((s) => `${s.ingredient_name} (${qty(s.quantity)})`).join(", ")}
                </div>
              )}
              {last.warnings.length > 0 && (
                <div className="alert alert-warn mt">
                  <strong>Stok uyarıları:</strong>
                  <ul className="warn-list">
                    {last.warnings.map((w) => <li key={w}>⚠ {w}</li>)}
                  </ul>
                </div>
              )}
            </Card>
          )}
        </div>
      </div>

      <Card title="Son satışlar">
        <DataTable
          compact
          rows={recent.data ?? []}
          rowKey={(r) => r.id}
          empty="Henüz satış yok."
          columns={[
            { key: "id", header: "No", render: (r) => `#${r.id}` },
            { key: "t", header: "Zaman", render: (r) => date(r.sold_at, true) },
            { key: "i", header: "Ürünler", render: (r) => r.items.map((i) => `${i.quantity}× ${i.product_name}`).join(", ") },
            { key: "s", header: "Kaynak", render: (r) => (r.source === "import" ? "CSV içe aktarım" : "Kasa") },
            { key: "tot", header: "Tutar", numeric: true, render: (r) => money(r.total_amount) },
          ]}
        />
      </Card>
    </>
  );
}
