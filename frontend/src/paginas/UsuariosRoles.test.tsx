import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "../App";
import { ProveedorEjemplo } from "../ejemplo";
import { ProveedorFoco } from "../foco";
import { ProveedorMarca } from "../marca";
import { UsuariosRoles } from "./UsuariosRoles";

const permisos = vi.hoisted(() => ({ lista: ["usuarios.leer", "roles.leer", "permisos.leer"] as string[] }));

vi.mock("../api", () => ({
  api: vi.fn((ruta: string) => {
    if (ruta === "/api/usuarios") {
      return Promise.resolve({ cuentas: [] });
    }
    if (ruta === "/api/roles") {
      return Promise.resolve({
        roles: [{ codigo: "usuario", nombre: "Usuario registrado", descripcion: "Consulta", permisos: [] }],
        matriz: { version: "0.1.0-propuesta" },
        estado_aprobacion: "pendiente_de_aprobacion",
        nota: "Propuesta.",
      });
    }
    if (ruta === "/api/permisos") {
      return Promise.resolve({ permisos: [] });
    }
    return Promise.resolve({});
  }),
  ErrorApi: class ErrorApi extends Error {},
}));

vi.mock("../sesion", async () => {
  const actual = await vi.importActual<typeof import("../sesion")>("../sesion");
  return {
    ...actual,
    useSesion: () => ({
      cargando: false,
      cuenta: {
        id: "1",
        identificador: "admin",
        nombre: "Administrador",
        correo: "admin@padgmc.example",
        activo: true,
        rol: { codigo: "administrador", nombre: "Administrador" },
        permisos: permisos.lista,
      },
      recargar: vi.fn(async () => undefined),
      cerrar: vi.fn(async () => undefined),
    }),
  };
});

describe("usuarios y roles", () => {
  afterEach(() => {
    cleanup();
    permisos.lista = ["usuarios.leer", "roles.leer", "permisos.leer"];
  });

  it("muestra las pestañas de cuentas y de roles", async () => {
    render(
      <MemoryRouter>
        <UsuariosRoles />
      </MemoryRouter>,
    );
    expect(await screen.findByRole("tab", { name: "Cuentas" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tab", { name: "Roles y permisos" })).toHaveAttribute("aria-selected", "false");
  });

  it("oculta la pestaña de cuentas si falta usuarios.leer", async () => {
    permisos.lista = ["roles.leer", "permisos.leer"];
    render(
      <MemoryRouter>
        <UsuariosRoles />
      </MemoryRouter>,
    );
    expect(await screen.findByRole("tab", { name: "Roles y permisos" })).toHaveAttribute("aria-selected", "true");
    expect(screen.queryByRole("tab", { name: "Cuentas" })).not.toBeInTheDocument();
  });

  it("oculta la pestaña de roles si falta roles.leer", async () => {
    permisos.lista = ["usuarios.leer"];
    render(
      <MemoryRouter>
        <UsuariosRoles />
      </MemoryRouter>,
    );
    expect(await screen.findByRole("tab", { name: "Cuentas" })).toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "Roles y permisos" })).not.toBeInTheDocument();
  });

  it("redirige /roles a la pantalla unificada", async () => {
    render(
      <MemoryRouter initialEntries={["/roles"]}>
        <ProveedorMarca>
          <ProveedorEjemplo>
            <ProveedorFoco>
              <App />
            </ProveedorFoco>
          </ProveedorEjemplo>
        </ProveedorMarca>
      </MemoryRouter>,
    );
    expect(await screen.findByRole("heading", { name: "Usuarios y roles" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Roles y permisos" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("button", { name: "Crear rol" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Roles" })).not.toBeInTheDocument();
  });
});
