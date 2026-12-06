"""Mide p50 y p95 de acceso, mapa e indicadores.

Los volúmenes que el cliente no fijó quedan como __________ .
Uso: BASE_URL=http://127.0.0.1:8080 python herramientas/medir_rendimiento.py
"""

import os
import statistics
import urllib.request

BASE = os.environ.get("BASE_URL", "http://127.0.0.1:8080").rstrip("/")
USUARIO = os.environ.get("MEDIR_USUARIO", "admin")
CLAVE = os.environ.get("MEDIR_CLAVE", "")
REPETICIONES = int(os.environ.get("MEDIR_REPETICIONES", "20"))
VOLUMEN = os.environ.get("MEDIR_VOLUMEN", "__________")


def percentil(muestras: list[float], p: float) -> float:
    if not muestras:
        return 0
    orden = sorted(muestras)
    indice = min(len(orden) - 1, max(0, round((len(orden) - 1) * p)))
    return orden[indice]


def medir(opener: urllib.request.OpenerDirector, ruta: str, datos: bytes | None = None) -> float:
    solicitud = urllib.request.Request(BASE + ruta, data=datos, method="POST" if datos else "GET")
    if datos:
        solicitud.add_header("Content-Type", "application/json")
    with opener.open(solicitud, timeout=30) as respuesta:
        respuesta.read()
        cabecera = respuesta.headers.get("Server-Timing", "")
    if "dur=" in cabecera:
        return float(cabecera.split("dur=")[1].split(",")[0])
    return 0


def main() -> None:
    if not CLAVE:
        raise SystemExit("Defina MEDIR_CLAVE.")
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor())
    cuerpo = f'{{"identificador":"{USUARIO}","contrasena":"{CLAVE}"}}'.encode()
    accesos = [medir(opener, "/api/auth/iniciar-sesion", cuerpo) for _ in range(REPETICIONES)]
    mapas = [medir(opener, "/api/mapas/calor") for _ in range(REPETICIONES)]
    indicadores = [medir(opener, "/api/dashboard/resumen") for _ in range(REPETICIONES)]
    print(f"Volumen de datos: {VOLUMEN}")
    for nombre, muestras in (("acceso", accesos), ("mapa", mapas), ("indicadores", indicadores)):
        print(
            f"{nombre}: n={len(muestras)} p50={percentil(muestras, 0.50):.1f} ms "
            f"p95={percentil(muestras, 0.95):.1f} ms media={statistics.fmean(muestras):.1f} ms"
        )


if __name__ == "__main__":
    main()
