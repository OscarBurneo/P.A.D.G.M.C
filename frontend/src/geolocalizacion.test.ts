import { describe, expect, it } from "vitest";
import { circuloPrecision, mensajeGeolocalizacion } from "./geolocalizacion";

describe("mensajes de geolocalización", () => {
  it("explica el contexto inseguro, la ausencia y los tres fallos del navegador", () => {
    expect(mensajeGeolocalizacion(null, { seguro: false, disponible: true })).toMatch(/HTTPS o en localhost/);
    expect(mensajeGeolocalizacion(null, { seguro: true, disponible: false })).toMatch(/no ofrece geolocalización/);
    expect(mensajeGeolocalizacion(1, { seguro: true, disponible: true })).toMatch(/no permitió/);
    expect(mensajeGeolocalizacion(2, { seguro: true, disponible: true })).toMatch(/No se pudo obtener/);
    expect(mensajeGeolocalizacion(3, { seguro: true, disponible: true })).toMatch(/tardó demasiado/);
    expect(mensajeGeolocalizacion(null, { seguro: true, disponible: true })).toBeNull();
  });

  it("cierra el anillo de precisión", () => {
    const anillo = circuloPrecision(-79.2, -4, 100);
    expect(anillo).not.toBeNull();
    expect(anillo![0]).toEqual(anillo![anillo!.length - 1]);
    expect(circuloPrecision(-79.2, -4, 0)).toBeNull();
  });
});