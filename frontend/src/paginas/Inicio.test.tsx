import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { Inicio } from "./Inicio";

vi.mock("../api", () => ({
  api: vi.fn((ruta: string) => {
    if (String(ruta).startsWith("/api/dashboard/indicadores")) {
      const vacio = { valor: null, sin_dato: true, etiqueta: "Sin dato", unidad: "", formula: "", motivo: "Sin dato" };
      return Promise.resolve({
        filtros_activos: [],
        kpis: {
          par_30: vacio,
          captaciones_ahorros: vacio,
          captaciones_dpf: vacio,
          cartera_total: vacio,
          microcredito: vacio,
          mujeres_con_credito: vacio,
          mujeres_con_capacitacion: vacio,
          cumplimiento_visitas: vacio,
          conversion_visitas: vacio,
          dias_ultima_visita: vacio,
        },
        series: {
          par_30: [],
          cartera_total: [],
          microcredito: [],
          captaciones_ahorros: [],
          captaciones_dpf: [],
          mujeres_con_credito: [],
          mujeres_con_capacitacion: [],
          cumplimiento_visitas: [],
          conversion_visitas: [],
          dias_ultima_visita: [],
        },
      });
    }
    return Promise.resolve({ dominios: {}, vacio: true, kpis: { total: 0, mes: null, provincia: null, agencia: null }, tendencia: [], provincias: [], agencias: [], eficiencia: { meses: [], filas: [], maximo: 0 }, ranking: [], filtros_activos: [] });
  }),
}));

vi.mock("../sesion", () => ({
  useSesion: () => ({
    cuenta: {
      id: "1",
      identificador: "admin",
      nombre: "Administrador",
      correo: "admin@padgmc.example",
      activo: true,
      rol: { codigo: "administrador", nombre: "Administrador" },
      permisos: ["mapas.ver"],
    },
    recargar: vi.fn(async () => undefined),
  }),
  puede: (cuenta: { permisos?: string[] } | null, permiso: string) => Boolean(cuenta?.permisos?.includes(permiso)),
}));

describe("inicio", () => {
  it("abre el dashboard analítico", async () => {
    render(
      <MemoryRouter>
        <Inicio />
      </MemoryRouter>,
    );
    expect(await screen.findByRole("button", { name: "Provincia: Todos" })).toBeInTheDocument();
  });
});
