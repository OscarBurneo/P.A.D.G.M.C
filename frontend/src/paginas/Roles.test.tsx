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
    expect(screen.getByRole("button", { name: "Eliminar rol" })).toHaveClass("boton-peligro");

    await usuario.click(screen.getByRole("button", { name: "Editar" }));
    const dialogo = screen.getByRole("dialog", { name: "Editar rol" });
    expect(dialogo).toHaveAttribute("aria-modal", "true");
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
    expect(screen.queryByRole("dialog", { name: "Editar rol" })).not.toBeInTheDocument();
  });

  it("exige la descripción antes de guardar", async () => {
    const usuario = userEvent.setup();
    render(<Roles />);
    await usuario.click(await screen.findByRole("button", { name: "Editar" }));
    const descripcion = screen.getByLabelText("Descripción");
    await usuario.clear(descripcion);
    await usuario.type(descripcion, "   ");
    await usuario.click(screen.getByRole("button", { name: "Guardar cambios" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("La descripción del rol es obligatoria.");
    expect(api.mock.calls.some((llamada) => llamada[1]?.method === "PATCH")).toBe(false);
    await usuario.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });
});
