import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type MovementType, type StockStatus, type StockStatusCode, type SuggestionBrief } from "../api/endpoints";
import { DataTable } from "../components/DataTable";
import { Badge, Button, Card, ErrorBanner, Field, Loading, Modal, PageHeader } from "../components/ui";
import { useToast } from "../components/Toast";
import { date, days, money, MOVEMENT_LABEL, parseNumber, qty, todayIso } from "../lib/format";
import { useRole } from "../lib/role";

type Tab = "status" | "movements" | "unmet";

function LotsModal({ s, onClose }: { s: StockStatus; onClose: () => void }) {
  const lots = useQuery({ queryKey: ["lots", s.ingredient_id], queryFn: () => api.stockLots({ ingredient_id: s.ingredient_id, only_active: true }) });
  return (
    <Modal title={`${s.code} · ${s.name}`} onClose={onClose} wide>
      <div className="kv-grid">
        <div><span>Eldeki stok</span><strong>{qty(s.on_hand, s.unit)}</strong></div>
        <div><span>Yoldaki sipariş</span><strong>{qty(s.on_order, s.unit)}</strong></div>
        <div><span>Stok pozisyonu (IP)</span><strong>{qty(s.ip, s.unit)}</strong></div>
        <div><span>Günlük tüketim (d̄)</span><strong>{qty(s.d_bar, s.unit)}</strong><em>{s.d_bar_source === "planned" ? "planlanan satıştan" : "hareketli ortalama"}</em></div>
        <div><span>Güvenlik stoğu (SS)</span><strong>{qty(s.ss, s.unit)}</strong></div>
        <div><span>Yeniden sipariş noktası (ROP)</span><strong>{qty(s.rop, s.unit)}</strong></div>
        <div><span>EOQ</span><strong>{qty(s.eoq, s.unit)}</strong></div>
        <div><span>Sipariş miktarı (Q̃)</span><strong>{qty(s.eoq_capped, s.unit)}</strong><em>{s.capped ? "raf ömrüyle sınırlı" : "sınırlama yok"}</em></div>
        <div><span>Stok karşılama süresi</span><strong>{days(s.coverage_days)}</strong><em>tedarik {days(s.lead_time_days)}</em></div>
        <div><span>Raf ömrü</span><strong>{days(s.shelf_life_days)}</strong></div>
      </div>
      <h3 className="mt">Stoktaki partiler (FIFO sırası)</h3>
      {lots.isLoading ? (
        <Loading />
      ) : (
        <DataTable
          compact
          rows={lots.data ?? []}
          rowKey={(r) => r.id}
          empty="Stokta parti yok."
          columns={[
            { key: "id", header: "Parti", render: (r) => `#${r.id}` },
            { key: "rd", header: "Teslim", render: (r) => date(r.received_date) },
            { key: "ed", header: "Son kullanma", render: (r) => date(r.expiry_date) },
            { key: "iq", header: "Başlangıç", numeric: true, render: (r) => qty(r.initial_quantity, r.unit) },
            { key: "rq", header: "Kalan", numeric: true, render: (r) => qty(r.remaining_quantity, r.unit) },
            { key: "uc", header: "Birim maliyet", numeric: true, render: (r) => money(r.unit_cost) },
          ]}
        />
      )}
    </Modal>
  );
}

function SuggestionNote({ items }: { items: SuggestionBrief[] }) {
  if (!items.length) return null;
  return <>{` · ${items.length} yeni sipariş önerisi oluştu`}</>;
}

function ReceiptModal({ list, preset, onClose }: { list: StockStatus[]; preset?: StockStatus; onClose: () => void }) {
  const qc = useQueryClient();
  const toast = useToast();
  const [ing, setIng] = useState<number | "">(preset?.ingredient_id ?? "");
  const [q, setQ] = useState("");
  const [d, setD] = useState(todayIso());
  const [note, setNote] = useState("");
  const [err, setErr] = useState<string>();
  const m = useMutation({
    mutationFn: () => api.receiveStock({ ingredient_id: ing as number, quantity: parseNumber(q)!, received_date: d || undefined, note: note || undefined }),
    onSuccess: (lot) => {
      toast(`${lot.ingredient_name}: ${qty(lot.initial_quantity, lot.unit)} teslim alındı (SKT ${date(lot.expiry_date)}).`);
      qc.invalidateQueries();
      onClose();
    },
  });
  const unit = list.find((x) => x.ingredient_id === ing)?.unit ?? "";
  const submit = () => {
    const v = parseNumber(q);
    if (!ing) return setErr("Ham madde seçin");
    if (v === null || v <= 0) return setErr("Miktar 0'dan büyük olmalı");
    setErr(undefined);
    m.mutate();
  };
  return (
    <Modal title="Mal kabul" onClose={onClose} footer={<><Button variant="secondary" onClick={onClose}>Vazgeç</Button><Button onClick={submit} disabled={m.isPending}>Kaydet</Button></>}>
      {m.error && <ErrorBanner error={m.error} />}
      <div className="form-grid">
        <Field label="Ham madde">
          <select value={ing} onChange={(e) => setIng(e.target.value ? Number(e.target.value) : "")}>
            <option value="">Seçin…</option>
            {list.map((s) => <option key={s.ingredient_id} value={s.ingredient_id}>{s.code} · {s.name}</option>)}
          </select>
        </Field>
        <Field label={`Miktar ${unit && `(${unit})`}`} error={err}><input inputMode="decimal" value={q} onChange={(e) => setQ(e.target.value)} /></Field>
        <Field label="Teslim tarihi"><input type="date" value={d} onChange={(e) => setD(e.target.value)} /></Field>
        <Field label="Not"><input value={note} onChange={(e) => setNote(e.target.value)} placeholder="İsteğe bağlı" /></Field>
      </div>
      <p className="small muted">Onaylanmış bir sipariş önerisinin teslimatıysa, “Sipariş Önerileri” ekranındaki “Teslim al” düğmesini kullanın; öneri otomatik kapanır.</p>
    </Modal>
  );
}

function AdjustModal({ list, preset, onClose }: { list: StockStatus[]; preset?: StockStatus; onClose: () => void }) {
  const qc = useQueryClient();
  const toast = useToast();
  const [ing, setIng] = useState<number | "">(preset?.ingredient_id ?? "");
  const [type, setType] = useState<"WASTE" | "COUNT">("WASTE");
  const [q, setQ] = useState("");
  const [note, setNote] = useState("");
  const [err, setErr] = useState<string>();
  const sel = list.find((x) => x.ingredient_id === ing);
  const m = useMutation({
    mutationFn: () => {
      const v = parseNumber(q)!;
      return api.adjustStock({ ingredient_id: ing as number, type, ...(type === "WASTE" ? { quantity: v } : { counted_quantity: v }), note: note || undefined });
    },
    onSuccess: (r) => {
      toast(<>{sel?.name}: {type === "WASTE" ? "fire" : "sayım düzeltmesi"} kaydedildi ({qty(r.delta_quantity, sel?.unit)})<SuggestionNote items={r.new_suggestions ?? []} /></>);
      qc.invalidateQueries();
      onClose();
    },
  });
  const submit = () => {
    const v = parseNumber(q);
    if (!ing) return setErr("Ham madde seçin");
    if (v === null || (type === "WASTE" ? v <= 0 : v < 0)) return setErr(type === "WASTE" ? "Fire miktarı 0'dan büyük olmalı" : "Sayılan miktar 0 veya daha büyük olmalı");
    setErr(undefined);
    m.mutate();
  };
  return (
    <Modal title="Fire / sayım düzeltmesi" onClose={onClose} footer={<><Button variant="secondary" onClick={onClose}>Vazgeç</Button><Button onClick={submit} disabled={m.isPending}>Kaydet</Button></>}>
      {m.error && <ErrorBanner error={m.error} />}
      <div className="seg mb" role="group" aria-label="Düzeltme türü">
        <button className={type === "WASTE" ? "on" : ""} onClick={() => setType("WASTE")}>Fire</button>
        <button className={type === "COUNT" ? "on" : ""} onClick={() => setType("COUNT")}>Sayım</button>
      </div>
      <div className="form-grid">
        <Field label="Ham madde">
          <select value={ing} onChange={(e) => setIng(e.target.value ? Number(e.target.value) : "")}>
            <option value="">Seçin…</option>
            {list.map((s) => <option key={s.ingredient_id} value={s.ingredient_id}>{s.code} · {s.name}</option>)}
          </select>
        </Field>
        <Field
          label={type === "WASTE" ? `Fire miktarı${sel ? ` (${sel.unit})` : ""}` : `Sayılan miktar${sel ? ` (${sel.unit})` : ""}`}
          error={err}
          hint={sel ? `Sistemdeki stok: ${qty(sel.on_hand, sel.unit)}` : undefined}
        >
          <input inputMode="decimal" value={q} onChange={(e) => setQ(e.target.value)} />
        </Field>
        <Field label="Not"><input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Ör. dökülme, sayım farkı" /></Field>
      </div>
    </Modal>
  );
}

export default function StockPage() {
  const { role } = useRole();
  const qc = useQueryClient();
  const toast = useToast();
  const [tab, setTab] = useState<Tab>("status");
  const [status, setStatus] = useState<StockStatusCode | "">("");
  const [mType, setMType] = useState<MovementType | "">("");
  const [detail, setDetail] = useState<StockStatus | null>(null);
  const [modal, setModal] = useState<{ kind: "receipt" | "adjust"; preset?: StockStatus } | null>(null);

  const all = useQuery({ queryKey: ["stock-status"], queryFn: () => api.stockStatus({ sort_by: "status" }) });
  const movements = useQuery({ queryKey: ["movements", mType], queryFn: () => api.stockMovements({ type: mType, limit: 200 }), enabled: tab === "movements" });
  const unmet = useQuery({ queryKey: ["unmet"], queryFn: () => api.unmetDemands({ limit: 200 }), enabled: tab === "unmet" });
  const expire = useMutation({
    mutationFn: () => api.expireStock(),
    onSuccess: (r) => {
      toast(r.expired_count ? `${r.expired_count} partinin son kullanma tarihi dolduğu için bozulma kaydı yazıldı.` : "Son kullanma tarihi dolmuş parti yok.", r.expired_count ? "warn" : "info");
      qc.invalidateQueries();
    },
  });

  if (all.isLoading) return <Loading />;
  if (all.error) return <ErrorBanner error={all.error} onRetry={() => all.refetch()} />;
  const list = all.data ?? [];
  const rows = status ? list.filter((s) => s.status === status) : list;
  const count = (c: StockStatusCode) => list.filter((s) => s.status === c).length;

  return (
    <>
      <PageHeader
        title="Stok"
        subtitle="Stok, teslim ve son kullanma tarihli partiler hâlinde tutulur; tüketim en eski partiden (FIFO) düşülür."
        actions={
          <>
            <Button onClick={() => setModal({ kind: "receipt" })}>Mal kabul</Button>
            <Button variant="secondary" onClick={() => setModal({ kind: "adjust" })}>Fire / sayım</Button>
            {role === "manager" && <Button variant="ghost" onClick={() => expire.mutate()} disabled={expire.isPending}>SKT kontrolü</Button>}
          </>
        }
      />
      <div className="tabs" role="tablist">
        <button role="tab" aria-selected={tab === "status"} className={tab === "status" ? "on" : ""} onClick={() => setTab("status")}>Stok durumu</button>
        <button role="tab" aria-selected={tab === "movements"} className={tab === "movements" ? "on" : ""} onClick={() => setTab("movements")}>Hareketler</button>
        <button role="tab" aria-selected={tab === "unmet"} className={tab === "unmet" ? "on" : ""} onClick={() => setTab("unmet")}>Karşılanamayan talep</button>
      </div>

      {tab === "status" && (
        <Card
          title="Ham madde stok durumu"
          actions={
            <div className="seg" role="group" aria-label="Durum filtresi">
              <button className={status === "" ? "on" : ""} onClick={() => setStatus("")}>Tümü ({list.length})</button>
              <button className={status === "CRITICAL" ? "on" : ""} onClick={() => setStatus("CRITICAL")}>⚠ Kritik ({count("CRITICAL")})</button>
              <button className={status === "REORDER" ? "on" : ""} onClick={() => setStatus("REORDER")}>● Sipariş ver ({count("REORDER")})</button>
              <button className={status === "OK" ? "on" : ""} onClick={() => setStatus("OK")}>✓ Yeterli ({count("OK")})</button>
            </div>
          }
        >
          <DataTable
            rows={rows}
            rowKey={(r) => r.ingredient_id}
            onRowClick={setDetail}
            rowClassName={(r) => (r.active ? undefined : "row-muted")}
            columns={[
              { key: "code", header: "Kod", sortValue: (r) => r.code, render: (r) => r.code },
              { key: "name", header: "Ham madde", sortValue: (r) => r.name, render: (r) => r.name },
              { key: "oh", header: "Eldeki", numeric: true, sortValue: (r) => r.on_hand, render: (r) => qty(r.on_hand, r.unit) },
              { key: "oo", header: "Yolda", numeric: true, render: (r) => (r.on_order ? qty(r.on_order, r.unit) : "—") },
              { key: "rop", header: "ROP", numeric: true, render: (r) => qty(r.rop, r.unit) },
              { key: "q", header: "Sipariş miktarı", numeric: true, render: (r) => <>{qty(r.eoq_capped, r.unit)}{r.capped && <span className="tag" title="Raf ömrüyle sınırlandırıldı">raf ömrü</span>}</> },
              { key: "cov", header: "Karşılama", numeric: true, sortValue: (r) => r.coverage_days, render: (r) => days(r.coverage_days) },
              { key: "exp", header: "En yakın SKT", sortValue: (r) => r.nearest_expiry, render: (r) => date(r.nearest_expiry) },
              { key: "st", header: "Durum", sortValue: (r) => ({ CRITICAL: 0, REORDER: 1, OK: 2 })[r.status] ?? 3, render: (r) => <Badge value={r.status} /> },
            ]}
          />
          <p className="small muted mt">
            <strong>Kritik:</strong> stok karşılama süresi ≤ tedarik süresi. <strong>Sipariş ver:</strong> stok pozisyonu (eldeki + yoldaki) ≤ ROP. Ayrıntı ve partiler için satıra tıklayın.
          </p>
        </Card>
      )}

      {tab === "movements" && (
        <Card
          title="Stok hareketleri (son 200)"
          actions={
            <select value={mType} onChange={(e) => setMType(e.target.value as MovementType | "")} aria-label="Hareket türü">
              <option value="">Tüm türler</option>
              {Object.entries(MOVEMENT_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          }
        >
          {movements.isLoading ? <Loading /> : movements.error ? <ErrorBanner error={movements.error} /> : (
            <DataTable
              compact
              rows={movements.data ?? []}
              rowKey={(r) => r.id}
              empty="Hareket yok."
              columns={[
                { key: "t", header: "Zaman", render: (r) => date(r.occurred_at, true) },
                { key: "n", header: "Ham madde", render: (r) => `${r.ingredient_code} · ${r.ingredient_name}` },
                { key: "ty", header: "Tür", render: (r) => MOVEMENT_LABEL[r.type] ?? r.type },
                { key: "q", header: "Miktar", numeric: true, render: (r) => <span className={r.quantity < 0 ? "text-danger" : "text-ok"}>{r.quantity > 0 ? "+" : ""}{qty(r.quantity)}</span> },
                { key: "ref", header: "Bağlantı", render: (r) => [r.sale_id && `Satış #${r.sale_id}`, r.lot_id && `Parti #${r.lot_id}`].filter(Boolean).join(" · ") || "—" },
                { key: "note", header: "Not", render: (r) => r.note ?? "" },
              ]}
            />
          )}
        </Card>
      )}

      {tab === "unmet" && (
        <Card title="Karşılanamayan talep (CSV içe aktarımı)">
          {unmet.isLoading ? <Loading /> : unmet.error ? <ErrorBanner error={unmet.error} /> : (
            <DataTable
              compact
              rows={unmet.data ?? []}
              rowKey={(r) => r.id}
              empty="Karşılanamayan talep kaydı yok."
              columns={[
                { key: "t", header: "Zaman", render: (r) => date(r.occurred_at, true) },
                { key: "n", header: "Ham madde", render: (r) => `${r.ingredient_code} · ${r.ingredient_name}` },
                { key: "q", header: "Eksik miktar", numeric: true, render: (r) => qty(r.quantity, r.unit) },
                { key: "s", header: "Satış", render: (r) => `#${r.sale_id}` },
              ]}
            />
          )}
        </Card>
      )}

      {detail && <LotsModal s={detail} onClose={() => setDetail(null)} />}
      {modal?.kind === "receipt" && <ReceiptModal list={list} preset={modal.preset} onClose={() => setModal(null)} />}
      {modal?.kind === "adjust" && <AdjustModal list={list} preset={modal.preset} onClose={() => setModal(null)} />}
    </>
  );
}
