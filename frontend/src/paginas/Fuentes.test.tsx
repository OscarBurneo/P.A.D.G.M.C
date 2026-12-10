import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Fuentes } from "./Fuentes";

const { api } = vi.hoisted(() => ({ api: vi.fn() }));

vi.mock("../api", async () => {
  const actual = await vi.importActual<typeof import("../api")>("../api");
  return { ...actual, api };
});

vi.mock("../cobertura", () => ({
  invalidarTerritorio: vi.fn(),
  cargarTerritorio: vi.fn(async () => ({
    fuente: {
      nombre: "Límites provinciales",
      licencia: "CC BY 4.0",
      licencia_url: "https://example.com/licencia",
      cita: "Cita de la fuente.",
      doi: "https://example.com/doi",
      url: "https://example.com/archivo",
      nota: "",
      srid: 4326,
    },
  })),
}));

const reciente = {
  id: "bbbbbbbb-1111-2222-3333-444444444444",
  creado_en: "2026-12-10T15:00:00.000Z",
  estado: "Completado",
  validos: 4,
  observadas: 1,
  rechazadas: 0,
  total: 5,
};

const antiguo = {
  id: "aaaaaaaa-1111-2222-3333-444444444444",
  creado_en: "2026-04-02T12:00:00.000Z",
  estado: "Pendiente",
  validos: 1,
  observadas: 2,
  rechazadas: 3,
  total: 6,
};

function territorio() {
  return Promise.resolve({
    fuente: {
      nombre: "Límites provinciales",
      licencia: "CC BY 4.0",
      licencia_url: "https://example.com/licencia",
      cita: "Cita de la fuente.",
      doi: "https://example.com/doi",
      url: "https://example.com/archivo",
      nota: "",
      srid: 4326,
    },
  });
}

describe("lotes en fuentes", () => {
  beforeEach(() => {
    api.mockReset();
  });

  afterEach(() => {
    cleanup();
  });

  it("lista los lotes del más reciente al más antiguo", async () => {
    api.mockImplementation((ruta: string) => {
      if (ruta === "/api/importaciones") {
        return Promise.resolve({
          nota: "Historial de archivos importados.",
          lotes: [antiguo, reciente],
        });
      }
      return territorio();
    });
    render(<Fuentes />);
    const recienteCorto = await screen.findByTitle(reciente.id);
    const antiguoCorto = screen.getByTitle(antiguo.id);
    expect(recienteCorto).toHaveTextContent(reciente.id.slice(0, 8));
    expect(antiguoCorto).toHaveTextContent(antiguo.id.slice(0, 8));
    expect(recienteCorto.compareDocumentPosition(antiguoCorto) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.getByText(new Date(reciente.creado_en).toLocaleString("es-EC"))).toBeInTheDocument();
    expect(screen.getByText("Completado")).toBeInTheDocument();
    expect(screen.getByText("Pendiente")).toBeInTheDocument();
    expect(screen.getByText("4 / 1 / 0 / 5")).toBeInTheDocument();
    expect(screen.getByText("1 / 2 / 3 / 6")).toBeInTheDocument();
    expect(screen.getByText("2 lotes")).toBeInTheDocument();
  });

  it("mantiene el texto actual cuando no hay lotes", async () => {
    api.mockResolvedValue({ nota: "Todavía no hay un archivo de socios cargado.", lotes: [] });
    render(<Fuentes />);
    expect(await screen.findByText("Este recorrido es el proceso previsto. Todavía no hay lotes de socios que lo alimenten.")).toBeInTheDocument();
    expect(screen.getByText("Sin lotes")).toBeInTheDocument();
    expect(screen.queryByRole("table", { name: "Lotes importados" })).not.toBeInTheDocument();
  });

  it("no muestra la tabla si el rol no puede consultar los lotes", async () => {
    api.mockRejectedValue(new Error("sin permiso"));
    render(<Fuentes />);
    expect(await screen.findByText("La consulta de lotes no está disponible para este rol.")).toBeInTheDocument();
    expect(screen.queryByRole("table", { name: "Lotes importados" })).not.toBeInTheDocument();
  });
});
