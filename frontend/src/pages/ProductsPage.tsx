import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate, useParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { api, type Product, type RecipeItemIn } from "../api/endpoints";
import { Button, Card, Empty, ErrorBanner, Field, Loading, Modal, PageHeader } from "../components/ui";
import { useToast } from "../components/Toast";
import { money, parseNumber, pct, qty, unitPrice } from "../lib/format";

interface Line {
  key: number;
  ingredient_id: number | "";
  net: string;
}

let lineSeq = 1;

function useDebounced<T>(value: T, ms: number): T {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}

function ProductForm({ product, onClose }: { product?: Product; onClose: (saved?: Product) => void }) {
  const qc = useQueryClient();
  const [code, setCode] = useState(product?.code ?? "");
  const [name, setName] = useState(product?.name ?? "");
  const [price, setPrice] = useState(String(product?.menu_price ?? ""));
  const [planned, setPlanned] = useState(String(product?.planned_daily_sales ?? "0"));
  const [active, setActive] = useState(product?.active ?? true);
  const [err, setErr] = useState<Record<string, string>>({});
  const save = useMutation({
    mutationFn: (body: { code: string; name: string; menu_price: number; planned_daily_sales: number; active: boolean }) =>
      product ? api.updateProduct(product.id, body) : api.createProduct(body),
    onSuccess: (p) => {
      qc.invalidateQueries();
      onClose(p);
    },
    onError: (e) => e instanceof ApiError && e.code === "DUPLICATE_CODE" && setErr({ code: "Bu kod zaten kullanılıyor" }),
  });
  const submit = () => {
    const e: Record<string, string> = {};
    const mp = parseNumber(price);
    const pl = parseNumber(planned);
    if (!code.trim()) e.code = "Zorunlu alan";
    if (!name.trim()) e.name = "Zorunlu alan";
    if (mp === null || mp < 0) e.price = "0 veya daha büyük bir sayı girin";
    if (pl === null || pl < 0) e.planned = "0 veya daha büyük bir sayı girin";
    setErr(e);
    if (Object.keys(e).length === 0) save.mutate({ code: code.trim(), name: name.trim(), menu_price: mp!, planned_daily_sales: pl!, active });
  };
  return (
    <Modal
      title={product ? `${product.name} bilgileri` : "Yeni ürün"}
      onClose={() => onClose()}
      footer={
        <>
          <Button variant="secondary" onClick={() => onClose()}>Vazgeç</Button>
          <Button onClick={submit} disabled={save.isPending}>Kaydet</Button>
        </>
      }
    >
      {save.error && !err.code && <ErrorBanner error={save.error} />}
      <div className="form-grid">
        <Field label="Kod" error={err.code}><input value={code} onChange={(e) => setCode(e.target.value)} placeholder="U16" /></Field>
        <Field label="Ad" error={err.name}><input value={name} onChange={(e) => setName(e.target.value)} /></Field>
        <Field label="Menü fiyatı (TL, KDV dahil)" error={err.price}><input inputMode="decimal" value={price} onChange={(e) => setPrice(e.target.value)} /></Field>
        <Field label="Planlanan günlük satış (adet)" error={err.planned} hint="İlk 14 gün tüketim tahmini bu değerden yapılır."><input inputMode="decimal" value={planned} onChange={(e) => setPlanned(e.target.value)} /></Field>
        <Field label="Durum">
          <select value={String(active)} onChange={(e) => setActive(e.target.value === "true")}>
            <option value="true">Aktif</option>
            <option value="false">Pasif</option>
          </select>
        </Field>
      </div>
    </Modal>
  );
}

function RecipeEditor({ product }: { product: Product }) {
  const qc = useQueryClient();
  const toast = useToast();
  const ingredients = useQuery({ queryKey: ["ingredients"], queryFn: () => api.listIngredients(false) });
  const recipe = useQuery({ queryKey: ["recipe", product.id], queryFn: () => api.getRecipe(product.id) });
  const [lines, setLines] = useState<Line[] | null>(null);

  useEffect(() => {
    if (recipe.data) setLines(recipe.data.lines.map((l) => ({ key: lineSeq++, ingredient_id: l.ingredient_id, net: String(l.net_quantity) })));
  }, [recipe.data]);

  const items: RecipeItemIn[] = useMemo(
    () =>
      (lines ?? [])
        .map((l) => ({ ingredient_id: l.ingredient_id as number, net_quantity: parseNumber(l.net) ?? NaN }))
        .filter((i) => i.ingredient_id && Number.isFinite(i.net_quantity) && i.net_quantity > 0),
    [lines],
  );
  const dupes = useMemo(() => {
    const seen = new Set<number>();
    const d = new Set<number>();
    for (const l of lines ?? []) if (l.ingredient_id) (seen.has(l.ingredient_id) ? d : seen).add(l.ingredient_id);
    return d;
  }, [lines]);
  const debouncedItems = useDebounced(items, 300);
  const dirty = recipe.data && JSON.stringify(debouncedItems) !== JSON.stringify(recipe.data.lines.map((l) => ({ ingredient_id: l.ingredient_id, net_quantity: l.net_quantity })));

  // Kaydetmeden önizleme (POST /products/recipe-preview)
  const preview = useQuery({
    queryKey: ["recipe-preview", product.menu_price, debouncedItems],
    queryFn: () => api.previewRecipe(product.menu_price, debouncedItems),
    enabled: debouncedItems.length > 0 && dupes.size === 0,
  });

  const save = useMutation({
    mutationFn: () => api.replaceRecipe(product.id, items),
    onSuccess: (r) => {
      toast(`${product.name} reçetesi kaydedildi · maliyet ${money(r.cost)}, marj ${pct(r.margin)}`);
      qc.invalidateQueries();
    },
  });

  if (recipe.isLoading || ingredients.isLoading || !lines) return <Loading />;
  if (recipe.error) return <ErrorBanner error={recipe.error} />;
  const ingList = ingredients.data ?? [];
  const ingById = new Map(ingList.map((i) => [i.id, i]));
  const shown = preview.data ?? (dirty ? undefined : recipe.data);
  const lineByIng = new Map((shown?.lines ?? []).map((l) => [l.ingredient_id, l]));
  const update = (key: number, patch: Partial<Line>) => setLines((ls) => ls!.map((l) => (l.key === key ? { ...l, ...patch } : l)));

  return (
    <>
      <div className="table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th style={{ width: "34%" }}>Ham madde</th>
              <th className="num">Net miktar</th>
              <th className="num">Fire</th>
              <th className="num">Brüt miktar</th>
              <th className="num">Birim fiyat</th>
              <th className="num">Maliyet</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {lines.map((l) => {
              const ing = l.ingredient_id ? ingById.get(l.ingredient_id) : undefined;
              const calc = l.ingredient_id ? lineByIng.get(l.ingredient_id) : undefined;
              const bad = l.ingredient_id && dupes.has(l.ingredient_id);
              return (
                <tr key={l.key}>
                  <td>
                    <select aria-label="Ham madde" value={l.ingredient_id} onChange={(e) => update(l.key, { ingredient_id: e.target.value ? Number(e.target.value) : "" })} className={bad ? "invalid" : ""}>
                      <option value="">Seçin…</option>
                      {ingList.map((i) => (
                        <option key={i.id} value={i.id} disabled={!i.active}>
                          {i.code} · {i.name} ({i.unit}){i.active ? "" : " – pasif"}
                        </option>
                      ))}
                    </select>
                    {bad && <div className="field-error">Bu ham madde reçetede iki kez var.</div>}
                  </td>
                  <td className="num">
                    <div className="input-unit">
                      <input aria-label="Net miktar" inputMode="decimal" value={l.net} onChange={(e) => update(l.key, { net: e.target.value })} />
                      <span>{ing?.unit ?? ""}</span>
                    </div>
                  </td>
                  <td className="num">{ing ? pct(ing.waste_rate, 0) : "—"}</td>
                  <td className="num">{calc ? qty(calc.gross_quantity, calc.unit) : "—"}</td>
                  <td className="num">{ing ? unitPrice(ing.unit_price) : "—"}</td>
                  <td className="num">{calc ? money(calc.line_cost) : "—"}</td>
                  <td>
                    <button className="icon-btn" aria-label="Satırı sil" onClick={() => setLines((ls) => ls!.filter((x) => x.key !== l.key))}>×</button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div className="row space mt">
        <Button variant="secondary" onClick={() => setLines((ls) => [...ls!, { key: lineSeq++, ingredient_id: "", net: "" }])}>+ Satır ekle</Button>
        <div className="summary">
          <div><span>Porsiyon maliyeti</span><strong>{shown ? money(shown.cost) : "—"}</strong></div>
          <div><span>Net satış fiyatı (KDV hariç)</span><strong>{shown ? money(shown.net_price) : "—"}</strong></div>
          <div>
            <span>Brüt kâr marjı</span>
            <strong className={shown?.below_threshold ? "text-danger" : ""}>{shown ? `${shown.below_threshold ? "⚠ " : ""}${pct(shown.margin)}` : "—"}</strong>
          </div>
          {dirty && <div className="small muted">Kaydedilmemiş değişiklik var — değerler önizlemedir.</div>}
        </div>
      </div>
      {(save.error || preview.error) && <ErrorBanner error={save.error ?? preview.error} />}
      <div className="row end mt">
        <Button disabled={!dirty || save.isPending || dupes.size > 0 || items.length === 0} onClick={() => save.mutate()}>
          {save.isPending ? "Kaydediliyor…" : "Reçeteyi kaydet"}
        </Button>
      </div>
    </>
  );
}

export default function ProductsPage() {
  const { id } = useParams();
  const nav = useNavigate();
  const qc = useQueryClient();
  const toast = useToast();
  const products = useQuery({ queryKey: ["products"], queryFn: () => api.listProducts(false) });
  const costs = useQuery({ queryKey: ["costs"], queryFn: () => api.productCosts() });
  const [form, setForm] = useState<{ product?: Product } | null>(null);

  const selected = products.data?.find((p) => String(p.id) === id) ?? null;
  const costById = new Map((costs.data?.items ?? []).map((c) => [c.id, c]));

  const remove = useMutation({
    mutationFn: (p: Product) => api.deleteProduct(p.id),
    onSuccess: () => {
      toast("Ürün silindi.");
      nav("/urunler");
      qc.invalidateQueries();
    },
  });
  const deactivate = useMutation({
    mutationFn: (p: Product) => api.updateProduct(p.id, { active: false }),
    onSuccess: (p) => {
      toast(`${p.name} pasife alındı.`);
      remove.reset();
      qc.invalidateQueries();
    },
  });

  if (products.isLoading) return <Loading />;
  if (products.error) return <ErrorBanner error={products.error} onRetry={() => products.refetch()} />;
  const blocked = remove.error instanceof ApiError && remove.error.code === "INVALID_STATE";

  return (
    <>
      <PageHeader
        title="Ürünler & reçete"
        subtitle="Reçete satırları net miktar ve fire oranıyla girilir; brüt miktar, maliyet ve marj kaydetmeden önce gösterilir."
        actions={<Button onClick={() => setForm({})}>+ Yeni ürün</Button>}
      />
      <div className="grid-products">
        <Card title="Menü">
          <ul className="list">
            {(products.data ?? []).map((p) => {
              const c = costById.get(p.id);
              return (
                <li key={p.id}>
                  <button className={`list-item ${selected?.id === p.id ? "active" : ""} ${p.active ? "" : "row-muted"}`} onClick={() => nav(`/urunler/${p.id}`)}>
                    <span>
                      <span className="muted small">{p.code}</span> {p.name}
                      {!p.active && <span className="tag">pasif</span>}
                    </span>
                    <span className="small">
                      {c ? (c.has_recipe ? <span className={c.below_threshold ? "text-danger" : ""}>{pct(c.margin, 1)}</span> : <span className="text-warn">reçete yok</span>) : ""}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        </Card>
        {selected ? (
          <Card
            title={
              <>
                {selected.code} · {selected.name} <span className="muted small">· {money(selected.menu_price)} (KDV dahil)</span>
              </>
            }
            actions={
              <>
                <Button variant="secondary" onClick={() => setForm({ product: selected })}>Ürün bilgileri</Button>
                <Button variant="ghost" onClick={() => window.confirm(`${selected.name} silinsin mi?`) && remove.mutate(selected)}>Sil</Button>
              </>
            }
          >
            {blocked && (
              <div className="alert alert-warn">
                Bu ürün satıldığı için silinemez. <Button variant="secondary" onClick={() => deactivate.mutate(selected)}>Pasife al</Button>
              </div>
            )}
            {remove.error && !blocked && <ErrorBanner error={remove.error} />}
            <RecipeEditor key={selected.id} product={selected} />
          </Card>
        ) : (
          <Card>
            <Empty>Reçetesini görmek veya düzenlemek için soldan bir ürün seçin.</Empty>
          </Card>
        )}
      </div>
      {form && (
        <ProductForm
          product={form.product}
          onClose={(saved) => {
            setForm(null);
            if (saved) {
              toast(`${saved.name} kaydedildi.`);
              nav(`/urunler/${saved.id}`);
            }
          }}
        />
      )}
    </>
  );
}
