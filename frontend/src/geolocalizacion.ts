export type LecturaUbicacion = {
  longitud: number;
  latitud: number;
  precision: number | null;
};

const MENSAJE_INSEGURO =
  "La ubicación del navegador solo está disponible por HTTPS o en localhost. Puede marcar el punto en el mapa.";
const MENSAJE_AUSENTE = "Este navegador no ofrece geolocalización. Puede marcar el punto en el mapa.";
const MENSAJE_DENEGADA = "El navegador no permitió leer la ubicación. Puede marcar el punto en el mapa.";
const MENSAJE_NO_DISPONIBLE = "No se pudo obtener la ubicación. Puede marcar el punto en el mapa.";
const MENSAJE_TIMEOUT = "La lectura de la ubicación tardó demasiado. Puede marcar el punto en el mapa.";

export function mensajeGeolocalizacion(
  codigo: number | null,
  opciones: { seguro: boolean; disponible: boolean },
): string | null {
  if (!opciones.seguro) {
    return MENSAJE_INSEGURO;
  }
  if (!opciones.disponible) {
    return MENSAJE_AUSENTE;
  }
  if (codigo === 1) {
    return MENSAJE_DENEGADA;
  }
  if (codigo === 3) {
    return MENSAJE_TIMEOUT;
  }
  if (codigo === 2 || codigo != null) {
    return MENSAJE_NO_DISPONIBLE;
  }
  return null;
}

export function leerUbicacionActual(geo: Geolocation | undefined, seguro: boolean): Promise<LecturaUbicacion> {
  const previo = mensajeGeolocalizacion(null, { seguro, disponible: Boolean(geo) });
  if (previo) {
    return Promise.reject(new Error(previo));
  }
  return new Promise((resolve, reject) => {
    geo!.getCurrentPosition(
      (posicion) =>
        resolve({
          longitud: posicion.coords.longitude,
          latitud: posicion.coords.latitude,
          precision: Number.isFinite(posicion.coords.accuracy) ? posicion.coords.accuracy : null,
        }),
      (error) => reject(new Error(mensajeGeolocalizacion(error.code, { seguro: true, disponible: true }) ?? MENSAJE_NO_DISPONIBLE)),
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 },
    );
  });
}

/** Anillo aproximado en grados para dibujar la precisión en metros. */
export function circuloPrecision(longitud: number, latitud: number, metros: number | null): number[][] | null {
  if (metros == null || !Number.isFinite(metros) || metros <= 0) {
    return null;
  }
  const pasos = 64;
  const latitudRad = (latitud * Math.PI) / 180;
  const metrosPorGradoLat = 111_320;
  const metrosPorGradoLon = Math.max(1, 111_320 * Math.cos(latitudRad));
  const anillo: number[][] = [];
  for (let paso = 0; paso <= pasos; paso += 1) {
    const angulo = (paso / pasos) * Math.PI * 2;
    anillo.push([
      longitud + (metros * Math.cos(angulo)) / metrosPorGradoLon,
      latitud + (metros * Math.sin(angulo)) / metrosPorGradoLat,
    ]);
  }
  return anillo;
}
