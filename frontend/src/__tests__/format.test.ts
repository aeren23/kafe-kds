import { days, money, parseNumber, parsePercentInput, pct, qty } from "../lib/format";

describe("format", () => {
  it("formats money with two decimals and Turkish separators", () => {
    expect(money(39.8)).toBe("39,80 TL");
    expect(money(1040)).toBe("1.040,00 TL");
  });
  it("formats ratios as percent (Ek A: latte marjı)", () => {
    expect(pct(0.7811)).toBe("%78,11");
    expect(pct(0.6, 0)).toBe("%60");
    expect(pct(-0.0229)).toBe("−%2,29");
  });
  it("formats quantities with units", () => {
    expect(qty(22881.22, "ml")).toBe("22.881 ml");
    expect(qty(255.1, "ml")).toBe("255,1 ml");
    expect(qty(null)).toBe("—");
  });
  it("formats days", () => {
    expect(days(1.86)).toBe("1,86 gün");
  });
  it("parses Turkish decimal input", () => {
    expect(parseNumber("0,25")).toBe(0.25);
    expect(parseNumber("abc")).toBeNull();
    expect(parsePercentInput("%20")).toBeCloseTo(0.2);
    expect(parsePercentInput("")).toBeNull();
  });
});
