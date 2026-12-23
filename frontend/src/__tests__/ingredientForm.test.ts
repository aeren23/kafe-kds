import { validateIngredientForm } from "../pages/IngredientsPage";

const base = {
  code: "H99", name: "Deneme", unit: "ml", package_size: "12000", package_price: "980",
  waste_rate: "2", lead_time_days: "2", order_cost: "60", shelf_life_days: "90", active: "true",
};

describe("validateIngredientForm", () => {
  it("converts percent fire rate to ratio", () => {
    const r = validateIngredientForm(base);
    expect(r.value?.waste_rate).toBeCloseTo(0.02);
    expect(r.value?.package_size).toBe(12000);
  });
  it("rejects invalid values", () => {
    const r = validateIngredientForm({ ...base, code: " ", package_size: "0", waste_rate: "100", shelf_life_days: "1,5" });
    expect(r.value).toBeUndefined();
    expect(Object.keys(r.errors).sort()).toEqual(["code", "package_size", "shelf_life_days", "waste_rate"]);
  });
});
