import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it } from "vitest";
import { TarjetaAviso, type Aviso } from "./avisos";

const aviso: Aviso = {
  id: "a1",
  nivel: "exito",
  tipo: "exito",
  titulo: "Importación terminada",
  mensaje: "La importación «socios.csv» terminó correctamente.",
  texto: "La importación «socios.csv» terminó correctamente.",
  fecha: "2026-12-10T15:00:00.000Z",
  leida: false,
};

describe("tarjeta de aviso", () => {
  afterEach(() => {
    cleanup();
    localStorage.clear();
  });

  it("muestra título, mensaje, fecha y el estado no leída", async () => {
    const usuario = userEvent.setup();
    const marcas: boolean[] = [];
    render(<TarjetaAviso aviso={aviso} onLeida={(_id, leida) => marcas.push(leida)} />);
    expect(screen.getByText("Importación terminada")).toBeInTheDocument();
    expect(screen.getByText(/terminó correctamente/)).toBeInTheDocument();
    expect(screen.getByText(/No leída/)).toBeInTheDocument();
    await usuario.click(screen.getByRole("button"));
    expect(marcas).toEqual([true]);
  });
});
