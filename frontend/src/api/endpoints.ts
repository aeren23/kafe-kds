import { buildUrl, http } from "./client";
import type { components } from "./schema";

type S = components["schemas"];

export type Settings = S["SettingsOut"];
export type SettingsUpdate = S["SettingsUpdate"];
export type Ingredient = S["IngredientOut"];
export type IngredientCreate = S["IngredientCreate"];
export type IngredientUpdate = S["IngredientUpdate"];
export type IngredientUpdateResult = S["IngredientUpdateOut"];
export type AffectedProduct = S["AffectedProductOut"];
export type PriceHistoryItem = S["PriceHistoryItemOut"];
export type Product = S["ProductOut"];
export type ProductCreate = S["ProductCreate"];
export type ProductUpdate = S["ProductUpdate"];
export type ProductCost = S["ProductCostOut"];
export type ProductCostList = S["ProductCostListOut"];
export type RecipeItemIn = S["RecipeItemIn"];
export type RecipeDetail = S["RecipeDetailOut"];
export type RecipeLine = S["RecipeLineOut"];
export type SaleItemIn = S["SaleItemIn"];
export type SaleResult = S["SaleResultOut"];
export type Sale = S["SaleOut"];
export type StockStatus = S["IngredientStockStatusOut"];
export type StockLot = S["StockLotOut"];
export type StockMovement = S["StockMovementOut"];
export type UnmetDemand = S["UnmetDemandOut"];
export type StockReceiptIn = S["StockReceiptIn"];
export type StockAdjustmentIn = S["StockAdjustmentIn"];
export type StockAdjustmentResult = S["StockAdjustmentOut"];
export type StockExpireResult = S["StockExpireOut"];
export type Suggestion = S["PurchaseSuggestionOut"];
export type SuggestionBrief = S["SuggestionBriefOut"];
export type EvaluateResult = S["EvaluateReordersOut"];
export type Dashboard = S["DashboardOut"];
export type AbcAnalysis = S["AbcAnalysisOut"];
export type AbcItem = S["AbcItemOut"];
export type PriceScenarioIn = S["PriceScenarioIn"];
export type PriceScenarioResult = S["PriceScenarioOut"];
export type ScenarioProduct = S["ScenarioProductOut"];
export type ImportSalesResult = S["ImportSalesOut"];
export type SeedResult = S["SeedResponse"];

export type StockStatusCode = "CRITICAL" | "REORDER" | "OK";
export type SuggestionStatus = "PENDING" | "APPROVED" | "RECEIVED" | "REJECTED";
export type MovementType = "SALE" | "RECEIPT" | "WASTE" | "COUNT_ADJUSTMENT" | "SPOILAGE";

export const EXPORT_DATASETS = [
  { key: "stock-status", label: "Stok durumu" },
  { key: "product-costs", label: "Ürün maliyetleri" },
  { key: "abc", label: "ABC analizi" },
  { key: "movements", label: "Stok hareketleri" },
  { key: "sales", label: "Satışlar" },
  { key: "suggestions", label: "Sipariş önerileri" },
  { key: "unmet-demands", label: "Karşılanamayan talepler" },
  { key: "price-history", label: "Fiyat geçmişi" },
] as const;
export type ExportDataset = (typeof EXPORT_DATASETS)[number]["key"];

export const api = {
  health: () => http.get<S["HealthOut"]>("/health"),

  // Ayarlar
  getSettings: () => http.get<Settings>("/settings"),
  updateSettings: (body: SettingsUpdate) => http.put<Settings>("/settings", body),

  // Ham maddeler (G1, G4)
  listIngredients: (activeOnly = false) => http.get<Ingredient[]>("/ingredients", { active_only: activeOnly }),
  createIngredient: (body: IngredientCreate) => http.post<Ingredient>("/ingredients", body),
  updateIngredient: (id: number, body: IngredientUpdate) => http.put<IngredientUpdateResult>(`/ingredients/${id}`, body),
  deleteIngredient: (id: number) => http.del(`/ingredients/${id}`),
  priceHistory: (limit = 100) => http.get<PriceHistoryItem[]>("/ingredients/price-history", { limit }),

  // Ürünler ve reçete (G2, G3, G5)
  listProducts: (activeOnly = false) => http.get<Product[]>("/products", { active_only: activeOnly }),
  createProduct: (body: ProductCreate) => http.post<Product>("/products", body),
  updateProduct: (id: number, body: ProductUpdate) => http.put<Product>(`/products/${id}`, body),
  deleteProduct: (id: number) => http.del(`/products/${id}`),
  getRecipe: (id: number) => http.get<RecipeDetail>(`/products/${id}/recipe`),
  replaceRecipe: (id: number, items: RecipeItemIn[]) => http.put<RecipeDetail>(`/products/${id}/recipe`, { items }),
  previewRecipe: (menu_price: number, items: RecipeItemIn[]) =>
    http.post<RecipeDetail>("/products/recipe-preview", { menu_price, items }),
  productCosts: (threshold?: number) => http.get<ProductCostList>("/products/costs", { threshold }),

  // Satışlar (G6)
  createSale: (items: SaleItemIn[], sold_at?: string) => http.post<SaleResult>("/sales", { items, sold_at }),
  listSales: (q: { from?: string; to?: string; limit?: number } = {}) => http.get<Sale[]>("/sales", q),

  // Stok (G7, G8)
  stockStatus: (q: { status?: StockStatusCode | ""; sort_by?: "code" | "coverage_days" | "status"; as_of?: string } = {}) =>
    http.get<StockStatus[]>("/stock/status", q),
  stockLots: (q: { ingredient_id?: number; only_active?: boolean } = {}) => http.get<StockLot[]>("/stock/lots", q),
  stockMovements: (q: { ingredient_id?: number; type?: MovementType | ""; limit?: number } = {}) =>
    http.get<StockMovement[]>("/stock/movements", q),
  unmetDemands: (q: { ingredient_id?: number; limit?: number } = {}) => http.get<UnmetDemand[]>("/stock/unmet-demands", q),
  receiveStock: (body: StockReceiptIn) => http.post<StockLot>("/stock/receipts", body),
  adjustStock: (body: StockAdjustmentIn) => http.post<StockAdjustmentResult>("/stock/adjustments", body),
  expireStock: (as_of?: string) => http.post<StockExpireResult>("/stock/expire", { as_of }),

  // Sipariş önerileri (G9, G10)
  listSuggestions: (status?: SuggestionStatus | "") => http.get<Suggestion[]>("/purchase-suggestions", { status }),
  evaluateSuggestions: () => http.post<EvaluateResult>("/purchase-suggestions/evaluate"),
  decideSuggestion: (id: number, decision: "approve" | "reject", quantity?: number) =>
    http.post<Suggestion>(`/purchase-suggestions/${id}/decision`, { decision, quantity }),

  // Gösterge paneli (G11)
  dashboard: (threshold?: number) => http.get<Dashboard>("/dashboard", { threshold }),

  // Analiz (G13, G14)
  abc: () => http.get<AbcAnalysis>("/analysis/abc"),
  priceScenario: (body: PriceScenarioIn) => http.post<PriceScenarioResult>("/scenarios/price-increase", body),

  // Veri (G12) ve yönetim
  importSales: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return http.upload<ImportSalesResult>("/data/import/sales", form);
  },
  exportUrl: (dataset: ExportDataset) => buildUrl(`data/export/${dataset}`),
  seed: () => http.post<SeedResult>("/admin/seed", { reset: true }),
};
