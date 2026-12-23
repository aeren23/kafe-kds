import { useQuery } from "@tanstack/react-query";
import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import { api } from "./api/endpoints";
import { useRole } from "./lib/role";
import { LatteArt } from "./components/LatteArt";
import DashboardPage from "./pages/DashboardPage";
import SalesPage from "./pages/SalesPage";
import IngredientsPage from "./pages/IngredientsPage";
import ProductsPage from "./pages/ProductsPage";
import CostsPage from "./pages/CostsPage";
import StockPage from "./pages/StockPage";
import SuggestionsPage from "./pages/SuggestionsPage";
import AnalysisPage from "./pages/AnalysisPage";
import DataSettingsPage from "./pages/DataSettingsPage";

interface NavItem {
  to: string;
  label: string;
  roles: ("manager" | "cashier")[];
  req: string;
}

/** 9 ekran — docs/FRONTEND_HANDOFF.md §3 */
export const NAV: NavItem[] = [
  { to: "/", label: "Gösterge paneli", roles: ["manager"], req: "G11" },
  { to: "/satis", label: "Satış girişi", roles: ["manager", "cashier"], req: "G6" },
  { to: "/stok", label: "Stok", roles: ["manager", "cashier"], req: "G7, G8" },
  { to: "/siparis-onerileri", label: "Sipariş önerileri", roles: ["manager"], req: "G9, G10" },
  { to: "/ham-maddeler", label: "Ham maddeler", roles: ["manager"], req: "G1, G4" },
  { to: "/urunler", label: "Ürünler & reçete", roles: ["manager"], req: "G2" },
  { to: "/maliyet", label: "Maliyet & marj", roles: ["manager"], req: "G3, G5" },
  { to: "/analiz", label: "ABC & zam senaryosu", roles: ["manager"], req: "G13, G14" },
  { to: "/veri-ayarlar", label: "Veri & ayarlar", roles: ["manager"], req: "G12" },
];

function HealthDot() {
  const { data, isError } = useQuery({ queryKey: ["health"], queryFn: api.health, refetchInterval: 30_000, retry: 0 });
  const ok = !isError && data?.status === "ok";
  return (
    <span className={`health ${ok ? "health-ok" : "health-bad"}`} title={ok ? "API bağlı" : "API'ye ulaşılamıyor"}>
      <span className="dot" aria-hidden="true" />
      {ok ? "API bağlı" : "API bağlantısı yok"}
    </span>
  );
}

export default function App() {
  const { role, setRole } = useRole();
  const items = NAV.filter((n) => n.roles.includes(role));
  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <LatteArt size={42} handle={false} />
          <div>
            <div className="brand-name">Kafe KDS</div>
            <div className="brand-sub">Reçete · Stok · Maliyet</div>
          </div>
        </div>
        <nav aria-label="Ana menü">
          {items.map((n) => (
            <NavLink key={n.to} to={n.to} end={n.to === "/"} className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}>
              <span>{n.label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-foot">
          <div className="role-switch" role="group" aria-label="Kullanıcı rolü">
            <button className={role === "manager" ? "on" : ""} onClick={() => setRole("manager")}>
              Yönetici
            </button>
            <button className={role === "cashier" ? "on" : ""} onClick={() => setRole("cashier")}>
              Kasiyer
            </button>
          </div>
          <HealthDot />
        </div>
      </aside>
      <main className="content">
        <Routes>
          <Route path="/" element={role === "manager" ? <DashboardPage /> : <Navigate to="/satis" replace />} />
          <Route path="/satis" element={<SalesPage />} />
          <Route path="/stok" element={<StockPage />} />
          <Route path="/siparis-onerileri" element={<SuggestionsPage />} />
          <Route path="/ham-maddeler" element={<IngredientsPage />} />
          <Route path="/urunler" element={<ProductsPage />} />
          <Route path="/urunler/:id" element={<ProductsPage />} />
          <Route path="/maliyet" element={<CostsPage />} />
          <Route path="/analiz" element={<AnalysisPage />} />
          <Route path="/veri-ayarlar" element={<DataSettingsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}
