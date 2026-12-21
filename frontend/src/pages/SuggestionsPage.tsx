import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Suggestion, type SuggestionStatus } from "../api/endpoints";
import { DataTable } from "../components/DataTable";
import { Badge, Button, Card, ErrorBanner, Field, Loading, Modal, PageHeader } from "../components/ui";
import { useToast } from "../components/Toast";
import { date, parseNumber, qty, todayIso } from "../lib/format";

const FILTERS: { key: SuggestionStatus | ""; label: string }[] = [
  { key: "PENDING", label: "Bekleyen" },
  { key: "APPROVED", label: "Onaylanan" },
  { key: "RECEIVED", label: "Teslim alınan" },
  { key: "REJECTED", label: "Reddedilen" },
  { key: "", label: "Tümü" },
];

function ApproveModal({ s, onClose }: { s: Suggestion; onClose: () => void }) {
  const qc = useQueryClient();
  const toast = useToast();
  const [q, setQ] = useState(String(s.quantity));
  const [err, setErr] = useState<string>();
  const m = useMutation({
    mutationFn: (quantity: number) => api.decideSuggestion(s.id, "approve", quantity),
    onSuccess: (r) => {
      toast(`${r.ingredient_name}: ${qty(r.quantity, r.unit)} sipariş onaylandı${r.expected_delivery ? ` (beklenen teslim ${date(r.expected_delivery)})` : ""}.`);
      qc.invalidateQueries();
      onClose();
    },
  });
  const submit = () => {
    const v = parseNumber(q);
    if (v === null || v <= 0) return setErr("Miktar 0'dan büyük olmalı");
    m.mutate(v);
  };
  return (
    <Modal title={`${s.ingredient_name} siparişini onayla`} onClose={onClose} footer={<><Button variant="secondary" onClick={onClose}>Vazgeç</Button><Button onClick={submit} disabled={m.isPending}>Onayla</Button></>}>
      {m.error && <ErrorBanner error={m.error} />}
      <p>{s.reason}</p>
      <p className="small muted">Öneri anındaki stok pozisyonu {qty(s.ip_at_creation, s.unit)}, ROP {qty(s.rop_at_creation, s.unit)}.</p>
      <Field label={`Sipariş miktarı (${s.unit})`} error={err} hint="Önerilen miktar EOQ'dur; gerekirse değiştirebilirsiniz.">
        <input inputMode="decimal" value={q} onChange={(e) => setQ(e.target.value)} />
      </Field>
    </Modal>
  );
}

function ReceiveModal({ s, onClose }: { s: Suggestion; onClose: () => void }) {
  const qc = useQueryClient();
  const toast = useToast();
  const [q, setQ] = useState(String(s.quantity));
  const [d, setD] = useState(todayIso());
  const [err, setErr] = useState<string>();
  const m = useMutation({
    mutationFn: (quantity: number) => api.receiveStock({ ingredient_id: s.ingredient_id, quantity, received_date: d, purchase_suggestion_id: s.id }),
    onSuccess: (lot) => {
      toast(`${lot.ingredient_name}: ${qty(lot.initial_quantity, lot.unit)} teslim alındı; öneri kapatıldı.`);
      qc.invalidateQueries();
      onClose();
    },
  });
  const submit = () => {
    const v = parseNumber(q);
    if (v === null || v <= 0) return setErr("Miktar 0'dan büyük olmalı");
    m.mutate(v);
  };
  return (
    <Modal title={`${s.ingredient_name} teslim al`} onClose={onClose} footer={<><Button variant="secondary" onClick={onClose}>Vazgeç</Button><Button onClick={submit} disabled={m.isPending}>Teslim al</Button></>}>
      {m.error && <ErrorBanner error={m.error} />}
      <div className="form-grid">
        <Field label={`Gelen miktar (${s.unit})`} error={err}><input inputMode="decimal" value={q} onChange={(e) => setQ(e.target.value)} /></Field>
        <Field label="Teslim tarihi"><input type="date" value={d} onChange={(e) => setD(e.target.value)} /></Field>
      </div>
    </Modal>
  );
}

export default function SuggestionsPage() {
  const qc = useQueryClient();
  const toast = useToast();
  const [filter, setFilter] = useState<SuggestionStatus | "">("PENDING");
  const [approve, setApprove] = useState<Suggestion | null>(null);
  const [receive, setReceive] = useState<Suggestion | null>(null);
  const q = useQuery({ queryKey: ["suggestions", filter], queryFn: () => api.listSuggestions(filter) });

  const evaluate = useMutation({
    mutationFn: api.evaluateSuggestions,
    onSuccess: (r) => {
      toast(r.created_count ? `${r.created_count} yeni sipariş önerisi oluşturuldu.` : "Yeni öneri gerekmiyor: tüm stok pozisyonları ROP'un üzerinde ya da açık önerisi var.", r.created_count ? "ok" : "info");
      setFilter("PENDING");
      qc.invalidateQueries();
    },
  });
  const reject = useMutation({
    mutationFn: (s: Suggestion) => api.decideSuggestion(s.id, "reject"),
    onSuccess: (s) => {
      toast(`${s.ingredient_name} önerisi reddedildi.`, "info");
      qc.invalidateQueries();
    },
  });

  return (
    <>
      <PageHeader
        title="Sipariş önerileri"
        subtitle="Stok pozisyonu (eldeki + yoldaki) ROP'a indiğinde, raf ömrüyle sınırlandırılmış EOQ kadar sipariş önerilir."
        actions={<Button onClick={() => evaluate.mutate()} disabled={evaluate.isPending}>{evaluate.isPending ? "Taranıyor…" : "Stokları tara ve öneri üret"}</Button>}
      />
      {(evaluate.error || reject.error) && <ErrorBanner error={evaluate.error ?? reject.error} />}
      <Card
        actions={
          <div className="seg" role="group" aria-label="Durum filtresi">
            {FILTERS.map((f) => (
              <button key={f.key} className={filter === f.key ? "on" : ""} onClick={() => setFilter(f.key)}>{f.label}</button>
            ))}
          </div>
        }
        title="Öneriler"
      >
        {q.isLoading ? <Loading /> : q.error ? <ErrorBanner error={q.error} onRetry={() => q.refetch()} /> : (
          <DataTable
            rows={q.data ?? []}
            rowKey={(r) => r.id}
            empty={filter === "PENDING" ? "Bekleyen öneri yok. “Stokları tara” ile güncel duruma göre öneri üretebilirsiniz." : "Kayıt yok."}
            columns={[
              { key: "id", header: "No", sortValue: (r) => r.id, render: (r) => `#${r.id}` },
              { key: "n", header: "Ham madde", sortValue: (r) => r.ingredient_code, render: (r) => `${r.ingredient_code} · ${r.ingredient_name}` },
              { key: "q", header: "Miktar", numeric: true, render: (r) => qty(r.quantity, r.unit) },
              { key: "ip", header: "IP / ROP (öneri anı)", numeric: true, render: (r) => `${qty(r.ip_at_creation)} / ${qty(r.rop_at_creation)}` },
              { key: "c", header: "Oluşturma", sortValue: (r) => r.created_at, render: (r) => date(r.created_at, true) },
              { key: "e", header: "Beklenen teslim", render: (r) => date(r.expected_delivery) },
              { key: "s", header: "Durum", render: (r) => <Badge value={r.status} /> },
              {
                key: "a",
                header: "",
                render: (r) =>
                  r.status === "PENDING" ? (
                    <div className="row gap-s">
                      <Button onClick={() => setApprove(r)}>Onayla</Button>
                      <Button variant="secondary" disabled={reject.isPending} onClick={() => reject.mutate(r)}>Reddet</Button>
                    </div>
                  ) : r.status === "APPROVED" ? (
                    <Button variant="secondary" onClick={() => setReceive(r)}>Teslim al</Button>
                  ) : null,
              },
            ]}
          />
        )}
      </Card>
      {approve && <ApproveModal s={approve} onClose={() => setApprove(null)} />}
      {receive && <ReceiveModal s={receive} onClose={() => setReceive(null)} />}
    </>
  );
}
