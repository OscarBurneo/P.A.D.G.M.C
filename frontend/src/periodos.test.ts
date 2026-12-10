import { describe, expect, it } from "vitest";
import { rangoPeriodo } from "./periodos";

describe("periodos del dashboard", () => {
  const hoy = new Date(2026, 11, 10);

  it("arma rangos locales para los accesos rápidos", () => {
    expect(rangoPeriodo("hoy", hoy)).toEqual({ desde: "2026-12-10", hasta: "2026-12-10" });
    expect(rangoPeriodo("semana", hoy)).toEqual({ desde: "2026-12-04", hasta: "2026-12-10" });
    expect(rangoPeriodo("mes", hoy)).toEqual({ desde: "2026-11-10", hasta: "2026-12-10" });
    expect(rangoPeriodo("trimestre", hoy)).toEqual({ desde: "2026-09-10", hasta: "2026-12-10" });
    expect(rangoPeriodo("anio", hoy)).toEqual({ desde: "2025-12-10", hasta: "2026-12-10" });
  });
});
