import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Fuentes } from "./Fuentes";
import { Importar } from "./Importar";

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
  nombre: "socios_loja.csv",
  creado_en: "2026-12-10T15:00:00.000Z",
  estado: "Completado",
  estado_codigo: "completado",
  validos: 4,
  rechazadas: 0,
  cuenta_en_analisis: true,
};

const antiguo = {
  id: "aaaaaaaa-1111-2222-3333-444444444444",
  nombre: "carga_pendiente.csv",
  creado_en: "2026-04-02T12:00:00.000Z",
  estado: "Finalizado con errores",
  estado_codigo: "finalizado_con_errores",
  validos: 1,
  rechazadas: 3,
  cuenta_en_analisis: false,
};

function Ruta() {
  const ubicacion = useLocation();
  return <span>{`${ubicacion.pathname}${ubicacion.search}`}</span>;
}

function pintar() {
  return render(
    <MemoryRouter initialEntries={["/fuentes"]}>
      <Routes>
        <Route path="/fuentes" element={<Fuentes />} />
        <Route path="/importar" element={<Importar />} />
        <Route path="*" element={<Ruta />} />
      </Routes>
    </MemoryRouter>,
  );
}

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

  it("lista identificador, archivo, fecha, estado real y si cuenta en el análisis", async () => {
    api.mockImplementation((ruta: string) => {
      if (ruta === "/api/importaciones") {
        return Promise.resolve({
          nota: "Historial de archivos importados.",
          columnas: [],
          lotes: [antiguo, reciente],
        });
      }
      if (ruta === "/api/sincronizacion/oracle") {
        return Promise.resolve({
          configurado: true,
          mensaje: "Oracle está configurado. La sincronización lee solo las cuatro vistas de COAC_CORE.",
          ultimo: null,
          historial: [],
        });
      }
      if (ruta === `/api/importaciones/${reciente.id}`) {
        return Promise.resolve({ ...reciente, total: 4, fuente: "CSV", actualizado_en: reciente.creado_en });
      }
      return territorio();
    });
    const usuario = userEvent.setup();
    pintar();
    const mostrar = await screen.findByRole("button", { name: "Mostrar lotes" });
    expect(mostrar).toHaveAttribute("aria-expanded", "false");
    expect(mostrar).toHaveAttribute("aria-controls", "tabla-lotes-importados");
    expect(screen.queryByRole("table", { name: "Lotes importados" })).not.toBeInTheDocument();
    await usuario.click(mostrar);
    expect(mostrar).toHaveAttribute("aria-expanded", "true");
    expect(mostrar).toHaveAccessibleName("Ocultar lotes");
    expect(await screen.findByRole("columnheader", { name: "Archivo" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Filas válidas" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Filas rechazadas" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Cuenta en el análisis" })).toBeInTheDocument();
    const recienteCorto = screen.getByTitle(reciente.id);
    const antiguoCorto = screen.getByTitle(antiguo.id);
    expect(recienteCorto).toHaveTextContent(reciente.id.slice(0, 8));
    expect(antiguoCorto).toHaveTextContent(antiguo.id.slice(0, 8));
    expect(recienteCorto.compareDocumentPosition(antiguoCorto) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.getByText("socios_loja.csv")).toBeInTheDocument();
    expect(screen.getByText(new Date(reciente.creado_en).toLocaleString("es-EC"))).toBeInTheDocument();
    expect(screen.getByText("Completado")).toBeInTheDocument();
    expect(screen.getByText("Finalizado con errores")).toBeInTheDocument();
    expect(screen.getByText("Sí")).toBeInTheDocument();
    expect(screen.getByText("No")).toBeInTheDocument();
    expect(screen.queryByText("Con observaciones")).not.toBeInTheDocument();
    expect(screen.queryByText("Rechazado")).not.toBeInTheDocument();

    await usuario.click(screen.getByRole("button", { name: "Ocultar lotes" }));
    expect(screen.queryByRole("table", { name: "Lotes importados" })).not.toBeInTheDocument();
    await usuario.click(screen.getByRole("button", { name: "Mostrar lotes" }));
    await usuario.click(screen.getAllByRole("button", { name: "Ver detalle" })[0]);
    expect(await screen.findByRole("heading", { name: "socios_loja.csv" })).toBeInTheDocument();
    expect(api.mock.calls.some((llamada) => llamada[0] === `/api/importaciones/${reciente.id}`)).toBe(true);
  });

  it("mantiene el texto actual cuando no hay lotes", async () => {
    api.mockImplementation((ruta: string) => {
      if (ruta === "/api/sincronizacion/oracle") {
        return Promise.resolve({
          configurado: false,
          mensaje: "Oracle no está configurado.",
          ultimo: null,
          historial: [],
        });
      }
      return Promise.resolve({ nota: "Todavía no hay un archivo de socios cargado.", lotes: [] });
    });
    pintar();
    expect(await screen.findByText("Este recorrido es el proceso previsto. Todavía no hay lotes de socios que lo alimenten.")).toBeInTheDocument();
    expect(screen.getByText("Sin lotes")).toBeInTheDocument();
    expect(screen.queryByRole("table", { name: "Lotes importados" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Mostrar lotes" })).not.toBeInTheDocument();
  });

  it("no muestra la tabla si el rol no puede consultar los lotes", async () => {
    api.mockRejectedValue(new Error("sin permiso"));
    pintar();
    expect(await screen.findByText("La consulta de lotes no está disponible para este rol.")).toBeInTheDocument();
    expect(screen.queryByRole("table", { name: "Lotes importados" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Mostrar lotes" })).not.toBeInTheDocument();
  });
});
