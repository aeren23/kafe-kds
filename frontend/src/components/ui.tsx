import { useEffect, type ReactNode } from "react";
import { ApiError, type InsufficientItem } from "../api/client";
import { qty, STATUS_LABEL } from "../lib/format";

export function PageHeader({ title, subtitle, actions, eyebrow }: { title: string; subtitle?: ReactNode; actions?: ReactNode; eyebrow?: ReactNode }) {
  return (
    <header className="page-header">
      <div>
        {eyebrow && <div className="eyebrow">{eyebrow}</div>}
        <h1>{title}</h1>
        {subtitle && <p className="muted">{subtitle}</p>}
      </div>
      {actions && <div className="row gap">{actions}</div>}
    </header>
  );
}

export function Card({ title, actions, children, className = "" }: { title?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`card ${className}`}>
      {(title || actions) && (
        <div className="card-head">
          {title && <h2>{title}</h2>}
          {actions && <div className="row gap">{actions}</div>}
        </div>
      )}
      {children}
    </section>
  );
}

export function StatCard({ label, value, tone = "neutral", hint }: { label: string; value: ReactNode; tone?: "neutral" | "danger" | "warn" | "ok" | "info"; hint?: string }) {
  return (
    <div className={`stat stat-${tone}`}>
      <div className="stat-value">{value}</div>
      <div className="stat-label">{label}</div>
      {hint && <div className="stat-hint">{hint}</div>}
    </div>
  );
}

const BADGE_TONE: Record<string, string> = {
  CRITICAL: "danger",
  REORDER: "warn",
  OK: "ok",
  PENDING: "warn",
  APPROVED: "info",
  RECEIVED: "ok",
  REJECTED: "muted",
  A: "danger",
  B: "warn",
  C: "ok",
};

const BADGE_ICON: Record<string, string> = { CRITICAL: "⚠", REORDER: "●", OK: "✓" };

/** Durum rozeti: renk tek başına anlam taşımaz; her zaman metin ve simge de gösterilir. */
export function Badge({ value, label }: { value: string; label?: string }) {
  const tone = BADGE_TONE[value] ?? "muted";
  const icon = BADGE_ICON[value];
  return (
    <span className={`badge badge-${tone}`}>
      {icon && <span aria-hidden="true">{icon} </span>}
      {label ?? STATUS_LABEL[value] ?? value}
    </span>
  );
}

export function Button({ children, variant = "primary", ...rest }: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "danger" | "ghost" }) {
  return (
    <button className={`btn btn-${variant}`} type="button" {...rest}>
      {children}
    </button>
  );
}

export function Loading({ text = "Yükleniyor…" }: { text?: string }) {
  return (
    <div className="loading" role="status">
      <span className="spinner" aria-hidden="true" /> {text}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty">{children}</div>;
}

/** API hatasını kullanıcıya anlaşılır biçimde gösterir (FRONTEND_HANDOFF §4). */
export function ErrorBanner({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  if (!error) return null;
  const e = error instanceof ApiError ? error : null;
  const message = e?.message ?? (error instanceof Error ? error.message : "Beklenmeyen bir hata oluştu.");
  const insufficient = e?.code === "INSUFFICIENT_STOCK" ? (e.items as InsufficientItem[]) : [];
  return (
    <div className="alert alert-danger" role="alert">
      <div className="row space">
        <strong>{message}</strong>
        {onRetry && (
          <Button variant="ghost" onClick={onRetry}>
            Tekrar dene
          </Button>
        )}
      </div>
      {e?.code === "INVALID_STATE" && <p className="small">İpucu: kayıt silinemiyorsa “Pasife al” seçeneğini kullanın veya listeyi yenileyin.</p>}
      {insufficient.length > 0 && (
        <table className="table compact mt">
          <thead>
            <tr>
              <th>Ham madde</th>
              <th className="num">Gereken</th>
              <th className="num">Eldeki</th>
            </tr>
          </thead>
          <tbody>
            {insufficient.map((i) => (
              <tr key={i.ingredient_code}>
                <td>
                  {i.ingredient_code} – {i.ingredient_name}
                </td>
                <td className="num">{qty(i.required)}</td>
                <td className="num">{qty(i.available)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

export function Modal({ title, onClose, children, footer, wide }: { title: string; onClose: () => void; children: ReactNode; footer?: ReactNode; wide?: boolean }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="modal-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={`modal ${wide ? "modal-wide" : ""}`} role="dialog" aria-modal="true" aria-label={title}>
        <div className="modal-head">
          <h2>{title}</h2>
          <button className="icon-btn" aria-label="Kapat" onClick={onClose}>
            ×
          </button>
        </div>
        <div className="modal-body">{children}</div>
        {footer && <div className="modal-foot">{footer}</div>}
      </div>
    </div>
  );
}

export function Field({ label, children, hint, error }: { label: string; children: ReactNode; hint?: string; error?: string }) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      {children}
      {hint && !error && <span className="field-hint">{hint}</span>}
      {error && <span className="field-error">{error}</span>}
    </label>
  );
}
