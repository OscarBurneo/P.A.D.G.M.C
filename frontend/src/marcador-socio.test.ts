import { describe, expect, it } from "vitest";
import { ESTILO_MARCADOR_SOCIO } from "./marcador-socio";

describe("marcador del socio en la ficha", () => {
  it("se ve a cualquier zoom y contrasta con el punto del usuario", () => {
    expect(ESTILO_MARCADOR_SOCIO["circle-opacity"]).toBe(1);
    expect(ESTILO_MARCADOR_SOCIO["circle-stroke-opacity"]).toBe(1);
    expect(ESTILO_MARCADOR_SOCIO["circle-radius"]).toBeGreaterThanOrEqual(6);
    expect(ESTILO_MARCADOR_SOCIO["circle-color"]).toBe("#FFCB35");
    expect(ESTILO_MARCADOR_SOCIO["circle-stroke-color"]).toBe("#003B68");
    expect(Array.isArray(ESTILO_MARCADOR_SOCIO["circle-radius"])).toBe(false);
  });
});