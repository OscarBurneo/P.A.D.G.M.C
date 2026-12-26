import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { SincronizarOracle } from "./SincronizarOracle";

const { api } = vi.hoisted(() => ({ api: vi.fn() }));

vi.mock("../api", async () => {
  const actual = await vi.importActual<typeof import("../api")>("../api");
  return { ...actual, api };
});

describe("sincronizar desde Oracle", () => {
  beforeEach(() => {
    api.mockReset();
  });

  afterEach(() => {
    cleanup();
  });

  it("muestra el resumen del lote sincronizado", async () => {
    api.mockImplementation((ruta: string, opciones?: RequestInit) => {
      if (opciones?.method === "POST") {
        return Promise.resolve({
          id: "lote-oracle",
          estado: "Completado",
          estado_codigo: "completado",
          sincronizados: 2,
          actualizados: 0,
          conteos: { cartera: 3, visitas: 4 },
        });
      }
      if (ruta === "/api/sincronizacion/oracle") {
        return Promise.resolve({
          configurado: true,
          mensaje: "Oracle está configurado. La sincronización lee solo las cuatro vistas de COAC_CORE.",
          ultimo: {
            id: "lote-oracle",
            fecha: "2026-12-26T04:00:00.000Z",
            estado: "Completado",
            estado_codigo: "completado",
            sincronizados: 2,
            actualizados: 0,
            conteos: { cartera: 3, visitas: 4 },
          },
          historial: [],
        });
      }
      return Promise.resolve({});
    });
    const usuario = userEvent.setup();
    render(<SincronizarOracle />);
    expect(await screen.findByRole("button", { name: "Sincronizar desde Oracle" })).toBeInTheDocument();
    await usuario.click(screen.getByRole("button", { name: "Sincronizar desde Oracle" }));
    expect(await screen.findByText(/2 nuevos/)).toBeInTheDocument();
    expect(screen.getByText(/3 créditos/)).toBeInTheDocument();
  });

  it("muestra el error cuando Oracle no está disponible", async () => {
    api.mockImplementation((ruta: string, opciones?: RequestInit) => {
      if (opciones?.method === "POST") {
        return Promise.reject(new Error("Oracle no responde o rechazó la conexión de solo lectura."));
      }
      if (ruta === "/api/sincronizacion/oracle") {
        return Promise.resolve({
          configurado: true,
          mensaje: "Oracle está configurado. La sincronización lee solo las cuatro vistas de COAC_CORE.",
          ultimo: null,
          historial: [],
        });
      }
      return Promise.resolve({});
    });
    const usuario = userEvent.setup();
    render(<SincronizarOracle />);
    await usuario.click(await screen.findByRole("button", { name: "Sincronizar desde Oracle" }));
    expect(await screen.findByText("Oracle no responde o rechazó la conexión de solo lectura.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sincronizar desde Oracle" })).toHaveClass("primario");
  });
});
