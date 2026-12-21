import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

/**
 * Yetkilendirme kapsam dışında olduğundan (tez Alt bölüm 1.6) roller yalnızca arayüzde
 * ayrı menüler olarak gösterilir. Yönetici tüm ekranları, kasiyer/barista satış ve stok
 * kayıt ekranlarını görür.
 */
export type Role = "manager" | "cashier";

const RoleCtx = createContext<{ role: Role; setRole: (r: Role) => void }>({ role: "manager", setRole: () => {} });

function loadRole(): Role {
  try {
    return localStorage.getItem("kds-role") === "cashier" ? "cashier" : "manager";
  } catch {
    return "manager";
  }
}

export function RoleProvider({ children }: { children: ReactNode }) {
  const [role, setRole] = useState<Role>(loadRole);
  useEffect(() => {
    try {
      localStorage.setItem("kds-role", role);
    } catch {
      /* depolama kapalıysa yok say */
    }
  }, [role]);
  return <RoleCtx.Provider value={{ role, setRole }}>{children}</RoleCtx.Provider>;
}

export const useRole = () => useContext(RoleCtx);
