import { fireEvent, render, screen } from "@testing-library/react";
import { DataTable } from "../components/DataTable";

const rows = [
  { id: 1, name: "Süt", cov: 1.86 },
  { id: 2, name: "Çay", cov: null as number | null },
  { id: 3, name: "Krema", cov: 0.5 },
];

describe("DataTable", () => {
  it("sorts numerically and keeps empty values last", () => {
    render(
      <DataTable
        rows={rows}
        rowKey={(r) => r.id}
        columns={[
          { key: "n", header: "Ad", render: (r) => r.name },
          { key: "c", header: "Karşılama", sortValue: (r) => r.cov, render: (r) => String(r.cov) },
        ]}
      />,
    );
    fireEvent.click(screen.getByText("Karşılama"));
    const names = screen.getAllByRole("row").slice(1).map((r) => r.firstChild?.textContent);
    expect(names).toEqual(["Krema", "Süt", "Çay"]);
  });
  it("shows empty message", () => {
    render(<DataTable rows={[]} rowKey={() => 1} columns={[]} empty="Kayıt yok." />);
    expect(screen.getByText("Kayıt yok.")).toBeTruthy();
  });
});
