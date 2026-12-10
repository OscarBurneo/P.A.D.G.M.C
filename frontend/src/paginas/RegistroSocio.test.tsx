import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ErrorApi } from "../api";
import { RegistroSocio } from "./RegistroSocio";

const { api } = vi.hoisted(() => ({ api: vi.fn() }));
const permisos = vi.hoisted(() => ({ lista: ["registros.crear", "sesion.cerrar"] }));

vi.mock("../api", async () => {
  const actual = await vi.importActual<typeof import("../api")>("../api");
  return { ...actual, api };
});

vi.mock("../componentes/MapaEcuador", () => ({
  MapaEcuador: ({ onMarcar }: { onMarcar?: (longitud: number, latitud: number) => void }) => (
    <button type="button" onClick={() => onMarcar?.(-79.20422, -3.99313)}>
      Marcar en el mapa
    </button>
  ),
}));

vi.mock("../sesion", () => ({
  useSesion: () => ({
    cuenta: {
      id: "1",
      identificador: "admin",
      nombre: "Administrador",
      correo: "admin@example.com",
      activo: true,
      rol: { codigo: "administrador", nombre: "Administrador" },
      permisos: permisos.lista,
    },
  }),
  puede: (cuenta: { permisos?: string[] } | null, permiso: string) => Boolean(cuenta?.permisos?.includes(permiso)),
}));

const catalogo = {
  identificador: "PS-TEST01",
  actividades: ["Agencia Centro"],
  provincias: [
    { codigo: "loja", nombre: "Loja" },
    { codigo: "pichincha", nombre: "Pichincha" },
  ],
  cantones: [
    { provincia: "Loja", canton: "Loja" },
    { provincia: "Pichincha", canton: "Quito" },
  ],
  nota_territorio: "No hay geometría de cantón.",
  nota_actividad: "La lista sale de la columna agencia.",
};

const registro = {
  id: "u1",
  manual: true,
  identificador: "PS-TEST01",
  nombre: "Ana Pérez",
  actividad_economica: "Agencia Centro",
  provincia: "Loja",
  canton: "Loja",
  barrio: "San Sebastián",
  fecha: "2026-12-06",
  longitud: -79.20422,
  latitud: -3.99313,
};

describe("ficha de potencial socio", () => {
  beforeEach(() => {
    permisos.lista = ["registros.crear", "sesion.cerrar"];
    let envios = 0;
    api.mockImplementation((ruta: string, opciones?: { method?: string; body?: string }) => {
      if (ruta === "/api/socios/catalogo") {
        return Promise.resolve(catalogo);
      }
      if (ruta.startsWith("/api/socios/provincia")) {
        return Promise.resolve({ provincia: { codigo: "loja", nombre: "Loja" } });
      }
      if (ruta.startsWith("/api/socios/recientes")) {
        const vacio = ruta.includes("texto=nada");
        return Promise.resolve({ registros: vacio ? [] : [registro] });
      }
      if (ruta === "/api/socios" && opciones?.method === "POST") {
        envios += 1;
        if (envios > 1) {
          return Promise.reject(
            new ErrorApi("nombre: largo", 422, [
              { campo: "nombre", mensaje: "El nombre admite como máximo 60 caracteres." },
            ]),
          );
        }
        return Promise.resolve({ id: "u1" });
      }
      return Promise.resolve(undefined);
    });
  });

  afterEach(() => {
    cleanup();
    api.mockReset();
  });

  it("deshabilita la ficha sin el permiso y avisa que necesita autorización", async () => {
    permisos.lista = ["sesion.cerrar"];
    render(<RegistroSocio />);
    expect(await screen.findByText(/necesitas autorización/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Guardar registro" })).toBeDisabled();
    expect(screen.getByRole("textbox", { name: "Nombre" })).toBeDisabled();
  });

  it("guarda, marca el campo si la validación falla y lista el registro", async () => {
    const usuario = userEvent.setup();
    render(<RegistroSocio />);
    expect(await screen.findByDisplayValue("PS-TEST01")).toHaveAttribute("readonly");
    await usuario.selectOptions(screen.getByRole("combobox", { name: "Provincia" }), "Loja");
    const cantones = screen.getByRole("combobox", { name: "Cantón" });
    expect(within(cantones).getByRole("option", { name: "Loja" })).toBeInTheDocument();
    expect(within(cantones).queryByRole("option", { name: "Quito" })).not.toBeInTheDocument();
    await usuario.selectOptions(screen.getByRole("combobox", { name: "Cantón" }), "Loja");
    await usuario.selectOptions(screen.getByRole("combobox", { name: "Actividad económica" }), "Agencia Centro");
    await usuario.type(screen.getByRole("textbox", { name: "Nombre" }), "Ana Pérez");
    await usuario.type(screen.getByRole("textbox", { name: "Cédula" }), "1712345675");
    await usuario.type(screen.getByRole("textbox", { name: "Correo" }), "ana@example.com");
    await usuario.type(screen.getByRole("textbox", { name: "Barrio" }), "San Sebastián");
    expect(screen.getByText("Identificador provisional")).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Latitud" })).toHaveValue("");
    expect(screen.getByRole("textbox", { name: "Longitud" })).toHaveValue("");
    await usuario.click(screen.getByRole("button", { name: "Marcar en el mapa" }));
    expect(screen.getByRole("textbox", { name: "Latitud" })).toHaveValue("-3.99313");
    expect(screen.getByRole("textbox", { name: "Longitud" })).toHaveValue("-79.20422");
    expect(screen.getByRole("textbox", { name: "Latitud" })).toHaveAttribute("readonly");
    expect(screen.getByRole("textbox", { name: "Longitud" })).toHaveAttribute("readonly");
    await usuario.click(screen.getByRole("button", { name: "Guardar registro" }));
    const envios = api.mock.calls.filter((llamada) => llamada[0] === "/api/socios" && llamada[1]?.method === "POST");
    expect(envios.length).toBeGreaterThan(0);
    const cuerpo = JSON.parse(String(envios[0][1].body));
    expect(cuerpo.barrio).toBe("San Sebastián");
    expect(cuerpo.cedula).toBe("1712345675");
    expect(cuerpo.correo).toBe("ana@example.com");
    expect(cuerpo.latitud).toBeCloseTo(-3.99313);

    await usuario.type(screen.getByRole("textbox", { name: "Nombre" }), "Ana Pérez");
    await usuario.type(screen.getByRole("textbox", { name: "Cédula" }), "1712345675");
    await usuario.type(screen.getByRole("textbox", { name: "Correo" }), "ana@example.com");
    await usuario.type(screen.getByRole("textbox", { name: "Barrio" }), "San Sebastián");
    await usuario.click(screen.getByRole("button", { name: "Guardar registro" }));
    expect(await screen.findByText(/máximo 60 caracteres/)).toBeInTheDocument();

    expect(await screen.findByRole("cell", { name: "Ana Pérez" })).toBeInTheDocument();
    await usuario.click(screen.getByRole("button", { name: "Ver detalle" }));
    expect(screen.getByRole("heading", { name: "Detalle del registro" })).toBeInTheDocument();
    await usuario.click(screen.getByRole("button", { name: "Eliminar" }));
    expect(screen.getByRole("dialog", { name: "Confirmar eliminación" })).toBeInTheDocument();

    await usuario.type(screen.getByRole("textbox", { name: "Buscar" }), "nada");
    await usuario.click(screen.getByRole("button", { name: "Buscar" }));
    expect(api.mock.calls.some((llamada) => String(llamada[0]).includes("texto=nada"))).toBe(true);
  });

  it("rechaza una cédula con dígito verificador incorrecto antes de enviarla", async () => {
    const usuario = userEvent.setup();
    render(<RegistroSocio />);
    await screen.findByDisplayValue("PS-TEST01");
    await usuario.type(screen.getByRole("textbox", { name: "Cédula" }), "1712345676");
    await usuario.type(screen.getByRole("textbox", { name: "Correo" }), "ana@example.com");
    await usuario.type(screen.getByRole("textbox", { name: "Nombre" }), "Ana Pérez");
    await usuario.type(screen.getByRole("textbox", { name: "Barrio" }), "San Sebastián");
    await usuario.selectOptions(screen.getByRole("combobox", { name: "Actividad económica" }), "Agencia Centro");
    await usuario.selectOptions(screen.getByRole("combobox", { name: "Provincia" }), "Loja");
    await usuario.selectOptions(screen.getByRole("combobox", { name: "Cantón" }), "Loja");
    await usuario.click(screen.getByRole("button", { name: "Guardar registro" }));
    expect(await screen.findByText(/dígito verificador/)).toBeInTheDocument();
    expect(api.mock.calls.some((llamada) => llamada[0] === "/api/socios" && llamada[1]?.method === "POST")).toBe(false);
  });

  it("copia la ubicación del navegador al socio y preselecciona la provincia", async () => {
    const usuario = userEvent.setup();
    Object.defineProperty(window, "isSecureContext", { configurable: true, value: true });
    Object.defineProperty(navigator, "geolocation", {
      configurable: true,
      value: {
        getCurrentPosition: (exito: PositionCallback) =>
          exito({
            coords: {
              longitude: -79.20422,
              latitude: -3.99313,
              accuracy: 25,
              altitude: null,
              altitudeAccuracy: null,
              heading: null,
              speed: null,
              toJSON: () => ({}),
            },
            timestamp: Date.now(),
            toJSON: () => ({}),
          }),
      },
    });
    render(<RegistroSocio />);
    await screen.findByDisplayValue("PS-TEST01");
    await usuario.click(screen.getByRole("button", { name: "Usar mi ubicación" }));
    expect(await screen.findByText(/Ubicación aplicada en Loja/)).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Provincia" })).toHaveValue("Loja");
    expect(screen.getByRole("combobox", { name: "Cantón" })).toHaveValue("");
    expect(screen.getByRole("textbox", { name: "Latitud" })).toHaveValue("-3.99313");
    expect(screen.getByRole("textbox", { name: "Longitud" })).toHaveValue("-79.20422");
    expect(screen.getByRole("textbox", { name: "Latitud" })).toHaveAttribute("readonly");
    expect(screen.getByText(/25 m/)).toBeInTheDocument();
  });

  it("avisa si el navegador niega la ubicación y deja el formulario usable", async () => {
    const usuario = userEvent.setup();
    Object.defineProperty(window, "isSecureContext", { configurable: true, value: true });
    Object.defineProperty(navigator, "geolocation", {
      configurable: true,
      value: {
        getCurrentPosition: (_exito: PositionCallback, fallo?: PositionErrorCallback) =>
          fallo?.({
            code: 1,
            message: "denied",
            PERMISSION_DENIED: 1,
            POSITION_UNAVAILABLE: 2,
            TIMEOUT: 3,
          } as GeolocationPositionError),
      },
    });
    render(<RegistroSocio />);
    await screen.findByDisplayValue("PS-TEST01");
    await usuario.type(screen.getByRole("textbox", { name: "Nombre" }), "Ana");
    await usuario.click(screen.getByRole("button", { name: "Usar mi ubicación" }));
    expect(await screen.findByText(/no permitió leer la ubicación/i)).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Nombre" })).toHaveValue("Ana");
    expect(screen.getByRole("button", { name: "Guardar registro" })).toBeEnabled();
  });
});
