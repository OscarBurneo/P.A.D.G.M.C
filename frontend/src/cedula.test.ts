import { describe, expect, it } from "vitest";
import { cedulaValida, correoValido } from "./cedula";

describe("cédula ecuatoriana", () => {
  it("acepta el módulo 10 y rechaza provincia, tercer dígito, largo y verificador", () => {
    expect(cedulaValida("1712345675")).toBe(true);
    expect(cedulaValida("3012345678")).toBe(true);
    expect(cedulaValida("1712345676")).toBe(false);
    expect(cedulaValida("9912345675")).toBe(false);
    expect(cedulaValida("1762345675")).toBe(false);
    expect(cedulaValida("171234567")).toBe(false);
    expect(cedulaValida("171234567a")).toBe(false);
  });

  it("exige un correo con dominio", () => {
    expect(correoValido("ana@example.com")).toBe(true);
    expect(correoValido("sin-arroba")).toBe(false);
  });
});
