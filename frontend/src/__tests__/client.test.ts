import { ApiError, buildUrl, parseErrorBody } from "../api/client";

describe("api client", () => {
  it("parses the unified error envelope", () => {
    const e = parseErrorBody(409, {
      detail: {
        code: "INSUFFICIENT_STOCK",
        message: "Yetersiz stok nedeniyle satış kaydedilemedi; işlem geri alındı.",
        items: [{ ingredient_code: "H20", ingredient_name: "Tost Ekmeği", required: 83.33, available: 15 }],
      },
    });
    expect(e).toBeInstanceOf(ApiError);
    expect(e.code).toBe("INSUFFICIENT_STOCK");
    expect(e.status).toBe(409);
    expect(e.items).toHaveLength(1);
  });
  it("falls back for FastAPI default validation errors", () => {
    const e = parseErrorBody(422, { detail: [{ loc: ["body", "x"], msg: "bad" }] });
    expect(e.code).toBe("VALIDATION");
  });
  it("drops empty query params", () => {
    const u = buildUrl("stock/status", { status: "", sort_by: "code", as_of: undefined });
    expect(u).toMatch(/stock\/status\?sort_by=code$/);
  });
});
