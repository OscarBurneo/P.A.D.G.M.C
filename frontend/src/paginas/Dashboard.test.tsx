import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Dashboard } from "./Dashboard";

const { api } = vi.hoisted(() => ({ api: vi.fn() }));

vi.mock("../api", async () => {
  const actual = await vi.importActual<typeof import("../api")>("../api");
  return { ...actual, api };
});

function kpi(valor: number | null, unidad: string, etiqueta: string, formula: string, motivo: string | null = null) {
  return {
    valor,
    sin_dato: valor === null,
    etiqueta: valor === null ? "Sin dato" : etiqueta,
    unidad,
    formula,
    motivo,
  };
}

function indicadores(par30: number | null, extras: Partial<Record<string, ReturnType<typeof kpi>>> = {}) {
  const base = {
    par_30: kpi(par30, "%", par30 === null ? "Sin dato" : `${par30.toFixed(2)} %`, "PAR 30 = (Vencido + NDI) / Cartera Total"),
    captaciones_ahorros: kpi(550, "USD", "550,00", "Captaciones de ahorros"),
    captaciones_dpf: kpi(260, "USD", "260,00", "Captaciones DPF"),
    cartera_total: kpi(3500, "USD", "3.500,00", "Cartera Total"),
    microcredito: kpi(2500, "USD", "2.500,00", "Microcrédito"),
    mujeres_con_credito: kpi(2, "socias", "2", "Mujeres con crédito"),
    mujeres_con_capacitacion: kpi(null, "socias", "Sin dato", "Mujeres con capacitación", "El corte sincronizado no trae datos de capacitación"),
    cumplimiento_visitas: kpi(75, "%", "75.00 %", "Cumplimiento"),
    conversion_visitas: kpi(25, "%", "25.00 %", "Conversión"),
    dias_ultima_visita: kpi(10, "días", "10 días", "Días desde la última visita"),
    ...extras,
  };
  const serie = (valor: number | null) => [{ periodo: "2025-12", etiqueta: "Dic", valor, sin_dato: valor === null }];
  return {
    filtros_activos: [],
    kpis: base,
    series: {
      par_30: serie(par30),
      cartera_total: serie(3500),
      microcredito: serie(2500),
      captaciones_ahorros: [{ periodo: "corte", etiqueta: "Corte actual", valor: 550, sin_dato: false }],
      captaciones_dpf: [{ periodo: "corte", etiqueta: "Corte actual", valor: 260, sin_dato: false }],
      mujeres_con_credito: [{ periodo: "corte", etiqueta: "Corte actual", valor: 2, sin_dato: false }],
      mujeres_con_capacitacion: [{ periodo: "corte", etiqueta: "Corte actual", valor: null, sin_dato: true }],
      cumplimiento_visitas: serie(75),
      conversion_visitas: serie(25),
      dias_ultima_visita: serie(10),
    },
    nota: "Los KPI se calculan sobre el corte sincronizado.",
  };
}

const resumen = {
  vacio: false,
  filtros_activos: [] as { campo: string; etiqueta: string; operador: string; valores: string[] }[],
  kpis: {
    total: 7,
    mes: {
      periodo: "2024-04",
      etiqueta: "Abril 2024",
      frente_a: "Marzo 2024",
      registros: 4,
      anterior: 2,
      variacion: 100,
    },
    provincia: { nombre: "Loja", registros: 6 },
    agencia: { nombre: "Agencia Centro", registros: 3 },
  },
  tendencia: [
    { periodo: "2024-03", etiqueta: "Mar", anio: 2024, registros: 2, promedio_movil: null, anio_anterior: 0 },
    { periodo: "2024-04", etiqueta: "Abr", anio: 2024, registros: 4, promedio_movil: 2, anio_anterior: 1 },
  ],
  provincias: [
    { nombre: "Loja", registros: 6 },
    { nombre: "Pichincha", registros: 1 },
  ],
  agencias: [{ nombre: "Agencia Centro", registros: 3 }],
  eficiencia: {
    meses: [{ periodo: "2024-04", etiqueta: "Abr" }],
    filas: [{ agencia: "Agencia Centro", valores: [3] }],
    maximo: 3,
  },
  ranking: [{ agencia: "Agencia Centro", total: 3, porcentaje: 42.9, variacion: 50 }],
};

describe("dashboard de inicio", () => {
  afterEach(() => {
    cleanup();
  });

  beforeEach(() => {
    sessionStorage.clear();
    api.mockReset();
    api.mockImplementation((ruta: string) => {
      if (ruta.startsWith("/api/mapas/filtros")) {
        return Promise.resolve({
          dominios: {
            provincia: ["Loja", "Pichincha"],
            canton: ["Catamayo", "Quito"],
            canton_por_provincia: [
              { provincia: "Loja", canton: "Catamayo" },
              { provincia: "Pichincha", canton: "Quito" },
            ],
            agencia: ["Agencia Centro"],
            fecha: ["2024-03-10", "2024-04-02"],
            zona: [{ codigo: "loja", nombre: "Loja" }],
          },
        });
      }
      if (ruta.startsWith("/api/dashboard/indicadores") && ruta.includes("provincia=Loja")) {
        return Promise.resolve({
          ...indicadores(4.5),
          filtros_activos: [{ campo: "provincia", etiqueta: "Provincia declarada", operador: "en", valores: ["Loja"] }],
        });
      }
      if (ruta.startsWith("/api/dashboard/indicadores")) {
        return Promise.resolve(indicadores(10));
      }
      if (ruta.includes("provincia=Loja")) {
        return Promise.resolve({
          ...resumen,
          filtros_activos: [{ campo: "provincia", etiqueta: "Provincia declarada", operador: "en", valores: ["Loja"] }],
        });
      }
      if (ruta.startsWith("/api/dashboard/resumen")) {
        return Promise.resolve(resumen);
      }
      return Promise.resolve({});
    });
  });

  it("muestra los indicadores y filtra el dashboard al pulsar una provincia", async () => {
    const usuario = userEvent.setup();
    render(
      <MemoryRouter>
        <Dashboard />
      </MemoryRouter>,
    );
    expect(screen.queryByRole("tab", { name: "Mora" })).not.toBeInTheDocument();
    expect(await screen.findByText("7")).toBeInTheDocument();
    expect(screen.getByText("Abril 2024 · frente a Marzo 2024")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Provincia: Todos" })).toBeInTheDocument();
    await usuario.click(screen.getByRole("button", { name: "Loja, 6 registros" }));
    expect(await screen.findByRole("button", { name: "Quitar" })).toBeInTheDocument();
    const rutas = api.mock.calls.map((llamada) => String(llamada[0]));
    expect(rutas.some((ruta) => ruta.includes("provincia=Loja"))).toBe(true);
    await usuario.click(screen.getByRole("button", { name: "Hoy" }));
    const conPeriodo = api.mock.calls.map((llamada) => String(llamada[0]));
    expect(conPeriodo.some((ruta) => ruta.includes("fecha_desde=") && ruta.includes("fecha_hasta="))).toBe(true);
    expect(screen.getByRole("button", { name: "Último mes" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Último año" })).toBeInTheDocument();
    expect(screen.getByText("Al hacer clic en una barra se filtra todo el dashboard.")).toBeInTheDocument();
    await usuario.click(screen.getByRole("button", { name: "Cerrar aviso" }));
    expect(screen.queryByText("Al hacer clic en una barra se filtra todo el dashboard.")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Quitar" })).toBeInTheDocument();
  });

  it("muestra los KPI de Negocios y visitas y los actualiza al cambiar un filtro", async () => {
    const usuario = userEvent.setup();
    render(
      <MemoryRouter>
        <Dashboard />
      </MemoryRouter>,
    );
    expect(await screen.findByRole("region", { name: "KPI prioritarios de Negocios" })).toBeInTheDocument();
    expect(screen.getAllByText("PAR 30").length).toBeGreaterThan(0);
    expect(screen.getByText("10.00 %")).toBeInTheDocument();
    expect(screen.getAllByText("Captaciones de ahorros").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Captaciones DPF").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Cartera total").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Microcrédito").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Mujeres con crédito").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Mujeres con capacitación").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Sin dato").length).toBeGreaterThan(0);
    expect(screen.getAllByText("El corte sincronizado no trae datos de capacitación").length).toBeGreaterThan(0);
    expect(screen.getByRole("region", { name: "Visitas de campo" })).toBeInTheDocument();
    expect(screen.getAllByText("Cumplimiento de visitas").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Conversión de visitas").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Días desde la última visita").length).toBeGreaterThan(0);
    expect(screen.getByRole("region", { name: "Serie de PAR 30" })).toBeInTheDocument();
    await usuario.click(screen.getByRole("button", { name: "Loja, 6 registros" }));
    expect(await screen.findByText("4.50 %")).toBeInTheDocument();
    const rutas = api.mock.calls.map((llamada) => String(llamada[0]));
    expect(rutas.some((ruta) => ruta.startsWith("/api/dashboard/indicadores") && ruta.includes("provincia=Loja"))).toBe(true);
  });
});