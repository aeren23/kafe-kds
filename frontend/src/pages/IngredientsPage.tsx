import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError } from "../api/client";
import { api, type AffectedProduct, type Ingredient, type IngredientCreate } from "../api/endpoints";
import { DataTable } from "../components/DataTable";
import { Button, Card, ErrorBanner, Field, Loading, Modal, PageHeader } from "../components/ui";
import { useToast } from "../components/Toast";
import { date, days, money, parseNumber, pct, pp, unitPrice } from "../lib/format";

const EMPTY: IngredientCreate = {
  code: "",
  name: "",
  unit: "g",
  package_size: 1000,
  package_price: 0,
  waste_rate: 0,
  lead_time_days: 1,
  order_cost: 50,
  shelf_life_days: 30,
  active: true,
};

type FormState = Record<keyof IngredientCreate, string>;
const toForm = (i: IngredientCreate | Ingredient): FormState => ({
  code: i.code,
  name: i.name,
  unit: i.unit,
  package_size: String(i.package_size),
  package_price: String(i.package_price),
  waste_rate: String(+((i.waste_rate ?? 0) * 100).toFixed(4)),
  lead_time_days: String(i.lead_time_days),
  order_cost: String(i.order_cost),
  shelf_life_days: String(i.shelf_life_days),
  active: String(i.active ?? true),
});

/** Form değerlerini doğrular; hata varsa alan → mesaj sözlüğü döner. */
export function validateIngredientForm(f: FormState): { value?: IngredientCreate; errors: Partial<Record<keyof IngredientCreate, string>> } {
  const errors: Partial<Record<keyof IngredientCreate, string>> = {};
  const num = (k: keyof IngredientCreate, min: number, opts: { int?: boolean; gt?: boolean; max?: number } = {}) => {
    const v = parseNumber(f[k]);
    if (v === null) errors[k] = "Zorunlu alan";
    else if (opts.gt ? v <= min : v < min) errors[k] = opts.gt ? `${min}'dan büyük olmalı` : `En az ${min} olmalı`;
    else if (opts.max !== undefined && v >= opts.max) errors[k] = `${opts.max}'den küçük olmalı`;
    else if (opts.int && !Number.isInteger(v)) errors[k] = "Tam sayı olmalı";
    return v ?? 0;
  };
  if (!f.code.trim()) errors.code = "Zorunlu alan";
  if (!f.name.trim()) errors.name = "Zorunlu alan";
  const value: IngredientCreate = {
    code: f.code.trim(),
    name: f.name.trim(),
    unit: f.unit as IngredientCreate["unit"],
    package_size: num("package_size", 0, { gt: true }),
    package_price: num("package_price", 0),
    waste_rate: num("waste_rate", 0, { max: 100 }) / 100,
    lead_time_days: num("lead_time_days", 0, { int: true }),
    order_cost: num("order_cost", 0),
    shelf_life_days: num("shelf_life_days", 1, { int: true }),
    active: f.active === "true",
  };
  return Object.keys(errors).length ? { errors } : { value, errors };
}

function IngredientForm({ initial, editing, onClose, onSaved }: { initial: FormState; editing?: Ingredient; onClose: () => void; onSaved: (affected: AffectedProduct[], name: string) => void }) {
  const qc = useQueryClient();
  const [f, setF] = useState<FormState>(initial);
  const [errors, setErrors] = useState<Partial<Record<keyof IngredientCreate, string>>>({});
  const save = useMutation({
    mutationFn: async (v: IngredientCreate) => {
      if (editing) {
        const r = await api.updateIngredient(editing.id, v);
        return { affected: r.affected_products ?? [], name: r.name };
      }
      const r = await api.createIngredient(v);
      return { affected: [], name: r.name };
    },
    onSuccess: (r) => {
      qc.invalidateQueries();
      onSaved(r.affected, r.name);
    },
    onError: (e) => {
      if (e instanceof ApiError && e.code === "DUPLICATE_CODE") setErrors({ code: "Bu kod zaten kullanılıyor" });
    },
  });
  const set = (k: keyof FormState) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value });
  const submit = () => {
    const r = validateIngredientForm(f);
    setErrors(r.errors);
    if (r.value) save.mutate(r.value);
  };
  const size = parseNumber(f.package_size);
  const price = parseNumber(f.package_price);
  const derived = size && price !== null ? price / size : null;

  return (
    <Modal
      title={editing ? `${editing.code} · ${editing.name} düzenle` : "Yeni ham madde"}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Vazgeç</Button>
          <Button onClick={submit} disabled={save.isPending}>{save.isPending ? "Kaydediliyor…" : "Kaydet"}</Button>
        </>
      }
    >
      {save.error && !(save.error instanceof ApiError && save.error.code === "DUPLICATE_CODE") && <ErrorBanner error={save.error} />}
      <div className="form-grid">
        <Field label="Kod" error={errors.code}><input value={f.code} onChange={set("code")} placeholder="H25" /></Field>
        <Field label="Ad" error={errors.name}><input value={f.name} onChange={set("name")} /></Field>
        <Field label="Birim">
          <select value={f.unit} onChange={set("unit")}>
            <option value="g">g</option>
            <option value="ml">ml</option>
            <option value="set">set</option>
          </select>
        </Field>
        <Field label={`Paket miktarı (${f.unit})`} error={errors.package_size}><input inputMode="decimal" value={f.package_size} onChange={set("package_size")} /></Field>
        <Field label="Paket fiyatı (TL, KDV hariç)" error={errors.package_price} hint={derived !== null ? `Birim fiyat: ${unitPrice(derived)}/${f.unit}` : undefined}>
          <input inputMode="decimal" value={f.package_price} onChange={set("package_price")} />
        </Field>
        <Field label="Fire oranı (%)" error={errors.waste_rate}><input inputMode="decimal" value={f.waste_rate} onChange={set("waste_rate")} /></Field>
        <Field label="Tedarik süresi (gün)" error={errors.lead_time_days}><input inputMode="numeric" value={f.lead_time_days} onChange={set("lead_time_days")} /></Field>
        <Field label="Sipariş maliyeti (TL)" error={errors.order_cost}><input inputMode="decimal" value={f.order_cost} onChange={set("order_cost")} /></Field>
        <Field label="Raf ömrü (gün)" error={errors.shelf_life_days}><input inputMode="numeric" value={f.shelf_life_days} onChange={set("shelf_life_days")} /></Field>
        <Field label="Durum">
          <select value={f.active} onChange={set("active")}>
            <option value="true">Aktif</option>
            <option value="false">Pasif</option>
          </select>
        </Field>
      </div>
      {editing && <p className="small muted">Fiyat veya paket bilgisi değişirse fiyat geçmişine kaydedilir ve bu ham maddeyi kullanan ürünlerin maliyeti yeniden hesaplanır.</p>}
    </Modal>
  );
}

export default function IngredientsPage() {
  const qc = useQueryClient();
  const toast = useToast();
  const list = useQuery({ queryKey: ["ingredients"], queryFn: () => api.listIngredients(false) });
  const history = useQuery({ queryKey: ["price-history"], queryFn: () => api.priceHistory(20) });
  const [form, setForm] = useState<{ initial: FormState; editing?: Ingredient } | null>(null);
  const [affected, setAffected] = useState<{ name: string; items: AffectedProduct[] } | null>(null);
  const [filter, setFilter] = useState("");

  const remove = useMutation({
    mutationFn: (i: Ingredient) => api.deleteIngredient(i.id),
    onSuccess: () => {
      toast("Ham madde silindi.");
      qc.invalidateQueries();
    },
  });
  const deactivate = useMutation({
    mutationFn: (i: Ingredient) => api.updateIngredient(i.id, { active: false }),
    onSuccess: (r) => {
      toast(`${r.name} pasife alındı.`);
      remove.reset();
      qc.invalidateQueries();
    },
  });

  if (list.isLoading) return <Loading />;
  if (list.error) return <ErrorBanner error={list.error} onRetry={() => list.refetch()} />;
  const rows = (list.data ?? []).filter((i) => `${i.code} ${i.name}`.toLocaleLowerCase("tr").includes(filter.toLocaleLowerCase("tr")));
  const blocked = remove.error instanceof ApiError && remove.error.code === "INVALID_STATE" ? remove.variables : null;

  return (
    <>
      <PageHeader
        title="Ham maddeler"
        subtitle="Birim fiyat, paket fiyatı ve paket miktarından türetilir. Fiyat değişikliği bağlı ürünlerin maliyetine anında yansır."
        actions={<Button onClick={() => setForm({ initial: toForm(EMPTY) })}>+ Yeni ham madde</Button>}
      />

      {affected && (
        <div className="alert alert-info">
          <div className="row space">
            <strong>{affected.name} güncellendi · {affected.items.length} ürünün maliyeti değişti</strong>
            <Button variant="ghost" onClick={() => setAffected(null)}>Kapat</Button>
          </div>
          <table className="table compact mt">
            <thead>
              <tr><th>Ürün</th><th className="num">Eski maliyet</th><th className="num">Yeni maliyet</th><th className="num">Eski marj</th><th className="num">Yeni marj</th><th className="num">Değişim</th><th /></tr>
            </thead>
            <tbody>
              {affected.items.map((a) => (
                <tr key={a.product_id}>
                  <td>{a.name}</td>
                  <td className="num">{money(a.old_cost)}</td>
                  <td className="num">{money(a.new_cost)}</td>
                  <td className="num">{pct(a.old_margin)}</td>
                  <td className="num">{pct(a.new_margin)}</td>
                  <td className="num">{pp(a.new_margin - a.old_margin)}</td>
                  <td>{a.below_threshold ? <span className="text-danger">⚠ Eşik altında</span> : "✓"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {remove.error && !blocked && <ErrorBanner error={remove.error} />}
      {blocked && (
        <div className="alert alert-warn">
          <strong>{blocked.name} silinemiyor:</strong> reçetelerde veya stok kayıtlarında kullanılıyor.{" "}
          <Button variant="secondary" onClick={() => deactivate.mutate(blocked)}>Pasife al</Button>{" "}
          <Button variant="ghost" onClick={() => remove.reset()}>Vazgeç</Button>
        </div>
      )}

      <Card title={`${rows.length} ham madde`} actions={<input className="search" placeholder="Ara (kod veya ad)…" value={filter} onChange={(e) => setFilter(e.target.value)} />}>
        <DataTable
          rows={rows}
          rowKey={(r) => r.id}
          initialSort={{ key: "code", dir: "asc" }}
          rowClassName={(r) => (r.active ? undefined : "row-muted")}
          columns={[
            { key: "code", header: "Kod", sortValue: (r) => r.code, render: (r) => r.code },
            { key: "name", header: "Ad", sortValue: (r) => r.name, render: (r) => <>{r.name}{!r.active && <span className="tag">pasif</span>}</> },
            { key: "pkg", header: "Paket", numeric: true, render: (r) => `${r.package_size.toLocaleString("tr-TR")} ${r.unit} · ${money(r.package_price)}` },
            { key: "up", header: "Birim fiyat", numeric: true, sortValue: (r) => r.unit_price, render: (r) => `${unitPrice(r.unit_price)}/${r.unit}` },
            { key: "w", header: "Fire", numeric: true, sortValue: (r) => r.waste_rate, render: (r) => pct(r.waste_rate, 0) },
            { key: "l", header: "Tedarik", numeric: true, sortValue: (r) => r.lead_time_days, render: (r) => days(r.lead_time_days) },
            { key: "s", header: "Sipariş maliyeti", numeric: true, render: (r) => money(r.order_cost) },
            { key: "e", header: "Raf ömrü", numeric: true, sortValue: (r) => r.shelf_life_days, render: (r) => days(r.shelf_life_days) },
            {
              key: "act",
              header: "",
              render: (r) => (
                <div className="row gap-s">
                  <Button variant="secondary" onClick={() => setForm({ initial: toForm(r), editing: r })}>Düzenle</Button>
                  <Button variant="ghost" onClick={() => window.confirm(`${r.code} · ${r.name} silinsin mi?`) && remove.mutate(r)}>Sil</Button>
                </div>
              ),
            },
          ]}
        />
      </Card>

      <Card title="Son fiyat değişiklikleri">
        <DataTable
          compact
          rows={history.data ?? []}
          rowKey={(r) => r.id}
          empty="Henüz fiyat değişikliği yok."
          columns={[
            { key: "t", header: "Tarih", render: (r) => date(r.changed_at, true) },
            { key: "n", header: "Ham madde", render: (r) => `${r.ingredient_code} · ${r.ingredient_name}` },
            { key: "o", header: "Eski birim fiyat", numeric: true, render: (r) => unitPrice(r.old_unit_price) },
            { key: "nw", header: "Yeni birim fiyat", numeric: true, render: (r) => unitPrice(r.new_unit_price) },
            { key: "c", header: "Değişim", numeric: true, render: (r) => (r.old_unit_price ? pct(r.new_unit_price / r.old_unit_price - 1, 1) : "—") },
          ]}
        />
      </Card>

      {form && (
        <IngredientForm
          initial={form.initial}
          editing={form.editing}
          onClose={() => setForm(null)}
          onSaved={(items, name) => {
            setForm(null);
            toast(`${name} kaydedildi.`);
            if (items.length) setAffected({ name, items });
          }}
        />
      )}
    </>
  );
}
