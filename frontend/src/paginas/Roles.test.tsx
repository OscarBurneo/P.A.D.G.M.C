import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { Roles } from "./Roles";

const { api } = vi.hoisted(() => ({ api: vi.fn() }));

vi.mock("../api", async () => {
  const actual = await vi.importActual<typeof import("../api")>("../api");
  return { ...actual, api };
});

vi.mock("../sesion", () => ({
  useSesion: () => ({
    cuenta: {
      id: "1",
      identificador: "admin",
      nombre: "Administrador",
      rol: { codigo: "administrador", nombre: "Administrador" },
      permisos: ["roles.leer", "permisos.leer", "permisos.editar"],
    },
    recargar: vi.fn(async () => undefined),
  }),
}));

const ROLES = [
  {
    codigo: "usuario",
    nombre: "Usuario registrado",
    descripcion: "Consulta del atlas",
    permisos: ["sesion.cerrar"],
  },
];

describe("formulario de edición de rol", () => {
  beforeEach(() => {
    api.mockReset();
    api.mockImplementation((ruta: string, opciones?: RequestInit) => {
      if (ruta === "/api/roles" && !opciones?.method) {
        return Promise.resolve({
          roles: ROLES,
          matriz: { version: "0.1.0-propuesta", estado_aprobacion: "pendiente_de_aprobacion" },
          estado_aprobacion: "pendiente_de_aprobacion",
          nota: "Propuesta.",
        });
      }
      if (ruta === "/api/permisos") {
        return Promise.resolve({
          permisos: [
            { codigo: "sesion.cerrar", nombre: "Cerrar sesión", descripcion: "Sale", modulo: "sesión" },
          ],
        });
      }
      if (ruta === "/api/roles/usuario" && opciones?.method === "PATCH") {
        return Promise.resolve({
          rol: { ...ROLES[0], nombre: "Usuario de consulta" },
          sin_cambios: false,
        });
      }
      return Promise.resolve({});
    });
  });

  it("abre el formulario con los datos actuales y envía nombre y descripción", async () => {
    const usuario = userEvent.setup();
    render(<Roles />);
    expect(await screen.findByRole("button", { name: "Editar" })).toHaveClass("boton-ambar");
    expect(screen.getByRole("button", { name: "Crear rol" })).toHaveClass("boton-ambar");
    expect(screen.getByRole("button", { name: "Guardar permisos" })).toHaveClass("boton-ambar");
    expect(screen.getByRole("button", { name: "Eliminar rol" })).toHaveClass("boton-ambar");

    await usuario.click(screen.getByRole("button", { name: "Editar" }));
    expect(screen.getByRole("form", { name: "Editar rol" })).toBeInTheDocument();
    const nombre = screen.getByLabelText("Nombre");
    expect(nombre).toHaveValue("Usuario registrado");
    expect(screen.getByLabelText("Descripción")).toHaveValue("Consulta del atlas");
    await usuario.clear(nombre);
    await usuario.type(nombre, "Usuario de consulta");
    await usuario.click(screen.getByRole("button", { name: "Guardar cambios" }));

    await waitFor(() => {
      expect(api).toHaveBeenCalledWith(
        "/api/roles/usuario",
        expect.objectContaining({
          method: "PATCH",
          body: JSON.stringify({ nombre: "Usuario de consulta", descripcion: "Consulta del atlas" }),
        }),
      );
    });
    expect(await screen.findByText("Rol actualizado.")).toBeInTheDocument();
    expect(screen.queryByRole("form", { name: "Editar rol" })).not.toBeInTheDocument();
  });
});
