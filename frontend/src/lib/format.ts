/** Türkçe sayı, para, oran ve tarih biçimlendiricileri. */

const nf = (min: number, max: number) =>
  new Intl.NumberFormat("tr-TR", { minimumFractionDigits: min, maximumFractionDigits: max });

const n0 = nf(0, 0);
const n2 = nf(0, 2);
const n2f = nf(2, 2);

/** Miktar: en çok 2 ondalık, binlik ayırıcılı (16.500, 255,1). */
export function qty(v: number | null | undefined, unit?: string): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  const s = Math.abs(v) >= 1000 ? n0.format(v) : n2.format(v);
  return unit ? `${s} ${unit}` : s;
}

/** Para: iki ondalıklı TL (39,80 TL). */
export function money(v: number | null | undefined): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  return `${n2f.format(v)} TL`;
}

/** Birim fiyat: 6 ondalığa kadar, sondaki sıfırlar atılır. */
export function unitPrice(v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  return `${nf(2, 6).format(v)} TL`;
}

/** Oran → yüzde (0.7811 → %78,11). */
export function pct(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  const s = `%${nf(digits, digits).format(Math.abs(v) * 100)}`;
  return v < 0 ? `−${s}` : s;
}

/** Yüzde puan farkı (−2,29 yp). */
export function pp(v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  const s = nf(2, 2).format(v * 100);
  return `${v > 0 ? "+" : ""}${s} yp`;
}

/** Gün sayısı (1,86 gün). */
export function days(v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  return `${n2.format(v)} gün`;
}

/** ISO tarih/saat → 21.12.2026 veya 21.12.2026 14:05 */
export function date(v: string | null | undefined, withTime = false): string {
  if (!v) return "—";
  const d = new Date(v.length === 10 ? v + "T00:00:00" : v);
  if (Number.isNaN(d.getTime())) return v;
  const opts: Intl.DateTimeFormatOptions = { day: "2-digit", month: "2-digit", year: "numeric" };
  if (withTime) Object.assign(opts, { hour: "2-digit", minute: "2-digit" });
  return new Intl.DateTimeFormat("tr-TR", opts).format(d);
}

/** Bugünün tarihi (YYYY-MM-DD, yerel saat). */
export function todayIso(): string {
  const d = new Date();
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

/** "%20" veya "20" veya "0,2" gibi kullanıcı girdisini orana çevirir (yüzde olarak yorumlar). */
export function parsePercentInput(s: string): number | null {
  const t = s.replace("%", "").replace(",", ".").trim();
  if (t === "") return null;
  const v = Number(t);
  return Number.isFinite(v) ? v / 100 : null;
}

/** Türkçe ondalık virgül kabul eden sayı ayrıştırıcı. */
export function parseNumber(s: string): number | null {
  const t = s.replace(/\s/g, "").replace(",", ".");
  if (t === "") return null;
  const v = Number(t);
  return Number.isFinite(v) ? v : null;
}

export const STATUS_LABEL: Record<string, string> = {
  CRITICAL: "Kritik",
  REORDER: "Sipariş ver",
  OK: "Yeterli",
  PENDING: "Bekliyor",
  APPROVED: "Onaylandı",
  RECEIVED: "Teslim alındı",
  REJECTED: "Reddedildi",
};

export const MOVEMENT_LABEL: Record<string, string> = {
  SALE: "Satış",
  RECEIPT: "Mal kabul",
  WASTE: "Fire",
  COUNT_ADJUSTMENT: "Sayım düzeltmesi",
  SPOILAGE: "Bozulma (SKT)",
};
