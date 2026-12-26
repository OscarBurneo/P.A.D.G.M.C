"""Limpia, anonimiza y carga el dataset híbrido de COAC_CORE (HU-84 / PDGMC-101).

Dos modos:

* Híbrido: lee los Excel de Ahorros y DPF pasados por CLI, reemplaza cédulas,
  RUC e identificadores personales por `SOC-XXXXXX` y completa cartera y visitas
  con semilla fija.
* Autocontenido: si no hay Excel, genera 5.000 socios deterministas para levantar
  el entorno sin archivos privados.

No versionar los Excel reales ni el dataset exportado. Uso, desde la raíz:

    python herramientas/cargar_dataset_coac.py --exportar datos/coac_core/salida
    python herramientas/cargar_dataset_coac.py --ahorros ruta.xlsx --dpf ruta.xlsx --socios 5000
    python herramientas/cargar_dataset_coac.py --cargar-oracle
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import random
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

SEMILLA = 20261225
SOCIOS_DEFECTO = 5000
SOCIOS_MIN_HIBRIDO = 5000
SOCIOS_MAX_HIBRIDO = 10000
FECHA_CORTE = date(2025, 12, 31)
MARGEN_GRADOS = 0.02

RAIZ = Path(__file__).resolve().parents[1]
CATALOGO = RAIZ / "datos" / "coac_core" / "zonas_inec_2022.json"
CANTONES_GEO = RAIZ / "datos" / "coac_core" / "cantones-influencia.geojson"
PROVINCIAS_GEO = (
    RAIZ / "backend" / "app" / "recursos" / "geografia" / "ecuador-adm1.geojson"
)
DDL_TABLAS = RAIZ / "infra" / "oracle" / "init" / "01_esquema_coac_core.sql"
DDL_VISTAS = RAIZ / "infra" / "oracle" / "init" / "02_vistas_coac_core.sql"

TABLAS = (
    "ZONAS_GEOGRAFICAS",
    "SUCURSALES",
    "SOCIOS",
    "CUENTAS_AHORRO",
    "DPF",
    "CARTERA_CREDITO",
    "VISITAS_CAMPO",
)
VISTAS = (
    "V_SOCIOS_CAPTACIONES",
    "V_CARTERA_CREDITO",
    "V_SUCURSALES",
    "V_VISITAS_CAMPO",
)

# Caja de Ecuador continental. Galápagos queda fuera de la zona de influencia.
ECUADOR_LAT = (-5.10, 1.50)
ECUADOR_LON = (-81.10, -75.15)
INFLUENCIA_LAT = (-5.05, -3.00)
INFLUENCIA_LON = (-80.60, -78.20)

ALIAS_ID = (
    "cedula",
    "cédula",
    "ruc",
    "identificacion",
    "identificación",
    "numero_socio",
    "numerosocio",
    "id_socio",
    "socio",
    "codigo_socio",
    "nui",
)
ALIAS_SALDO = ("saldo", "saldo_contable", "saldo_ahorro", "saldo_ahorros", "valor")
ALIAS_MONTO = ("monto", "monto_dpf", "valor", "capital", "saldo")
ALIAS_ESTADO = ("estado", "estado_cuenta", "estado_dpf")
ALIAS_AGENCIA = ("agencia", "sucursal", "oficina", "nombre_agencia", "csucursal")
ALIAS_FECHA = ("fecha", "fecha_corte", "fecha_apertura", "fecha_vencimiento")
ALIAS_NOMBRE = (
    "nombre",
    "nombres",
    "nombre_socio",
    "razon_social",
    "cliente",
    "apellidos",
)

PATRON_DIGITOS = re.compile(r"\d{10,13}")
_COEF_CEDULA = (2, 1, 2, 1, 2, 1, 2, 1, 2)

GENEROS = ("F", "M")
ETNIAS = ("Mestizo", "Indígena", "Afroecuatoriano", "Montubio", "Blanco", "Otro")
PESOS_ETNIA = {
    "Loja": (0.946, 0.036, 0.006, 0.003, 0.009, 0.000),
    "El Oro": (0.912, 0.005, 0.040, 0.014, 0.027, 0.002),
    "Zamora Chinchipe": (0.795, 0.189, 0.007, 0.003, 0.005, 0.001),
}
INSTRUCCION = ("Ninguna", "Básica", "Bachillerato", "Superior", "Posgrado")
TIPOS_CREDITO = ("Consumo", "Microcrédito", "Vivienda", "Comercial")
RESULTADOS_VISITA = (
    "Contactado",
    "No ubicado",
    "Compromiso de pago",
    "Colocación",
    "Seguimiento",
)


def cedula_valida(valor: str) -> bool:
    cedula = valor.strip()
    if len(cedula) != 10 or not cedula.isdigit():
        return False
    provincia = int(cedula[:2])
    if not (1 <= provincia <= 24 or provincia == 30):
        return False
    if int(cedula[2]) >= 6:
        return False
    total = 0
    for digito, coeficiente in zip(cedula[:9], _COEF_CEDULA, strict=True):
        producto = int(digito) * coeficiente
        if producto > 9:
            producto -= 9
        total += producto
    return (10 - (total % 10)) % 10 == int(cedula[9])


def ruc_valido(valor: str) -> bool:
    ruc = valor.strip()
    if len(ruc) != 13 or not ruc.isdigit():
        return False
    if ruc.endswith("001") and cedula_valida(ruc[:10]):
        return True
    provincia = int(ruc[:2])
    if not (1 <= provincia <= 24 or provincia == 30):
        return False
    return ruc[2] in {"6", "9"}


def parece_identificador_personal(valor: object) -> bool:
    texto = str(valor).strip()
    if not texto:
        return False
    if cedula_valida(texto) or ruc_valido(texto):
        return True
    solo = re.sub(r"\D", "", texto)
    if solo != texto:
        return False
    if len(solo) == 10:
        provincia = int(solo[:2])
        return 1 <= provincia <= 24 or provincia == 30
    if len(solo) == 13:
        provincia = int(solo[:2])
        return 1 <= provincia <= 24 or provincia == 30
    return False


def extraer_identificadores(texto: str) -> list[str]:
    hallados: list[str] = []
    for coincidencia in PATRON_DIGITOS.finditer(texto):
        candidato = coincidencia.group(0)
        if parece_identificador_personal(candidato):
            hallados.append(candidato)
    return hallados


def punto_en_anillo(x: float, y: float, anillo: list) -> bool:
    dentro = False
    total = len(anillo)
    if total < 4:
        return False
    j = total - 1
    for i in range(total):
        xi, yi = anillo[i][0], anillo[i][1]
        xj, yj = anillo[j][0], anillo[j][1]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi) + xi):
            dentro = not dentro
        j = i
    return dentro


def punto_en_poligono(x: float, y: float, anillos: list) -> bool:
    if not anillos or not punto_en_anillo(x, y, anillos[0]):
        return False
    return all(not punto_en_anillo(x, y, hueco) for hueco in anillos[1:])


def punto_en_geometria(x: float, y: float, geometria: dict) -> bool:
    tipo = geometria["type"]
    if tipo == "Polygon":
        return punto_en_poligono(x, y, geometria["coordinates"])
    if tipo == "MultiPolygon":
        return any(
            punto_en_poligono(x, y, poligono) for poligono in geometria["coordinates"]
        )
    return False


def caja(geometria: dict) -> tuple[float, float, float, float]:
    xs: list[float] = []
    ys: list[float] = []

    def recorrer(nodo: object) -> None:
        if isinstance(nodo, list) and nodo and isinstance(nodo[0], int | float):
            xs.append(float(nodo[0]))
            ys.append(float(nodo[1]))
            return
        if isinstance(nodo, list):
            for hijo in nodo:
                recorrer(hijo)

    recorrer(geometria["coordinates"])
    return min(xs), min(ys), max(xs), max(ys)


def cargar_catalogo() -> dict:
    return json.loads(CATALOGO.read_text(encoding="utf-8"))


def cargar_cantones() -> dict[tuple[str, str], dict]:
    coleccion = json.loads(CANTONES_GEO.read_text(encoding="utf-8"))
    return {
        (f["properties"]["provincia"], f["properties"]["canton"]): f["geometry"]
        for f in coleccion["features"]
    }


def cargar_provincias() -> dict[str, dict]:
    coleccion = json.loads(PROVINCIAS_GEO.read_text(encoding="utf-8"))
    alias = {"Manabi": "Manabí", "Sucumbios": "Sucumbíos"}
    geometrias = {}
    for feature in coleccion["features"]:
        nombre = feature["properties"]["shapeName"]
        geometrias[alias.get(nombre, nombre)] = feature["geometry"]
        geometrias[nombre] = feature["geometry"]
    return geometrias


def _punto_interior(
    rng: random.Random,
    geometria: dict,
    lat0: float,
    lon0: float,
    provincia: dict | None = None,
) -> tuple[float, float]:
    def acepta(lon: float, lat: float) -> bool:
        if not punto_en_geometria(lon, lat, geometria):
            return False
        return provincia is None or punto_en_geometria(lon, lat, provincia)

    if acepta(lon0, lat0):
        lat, lon = lat0, lon0
    else:
        oeste, sur, este, norte = caja(geometria)
        lat = (sur + norte) / 2
        lon = (oeste + este) / 2
    for _ in range(80):
        cand_lat = round(lat + rng.uniform(-MARGEN_GRADOS, MARGEN_GRADOS), 6)
        cand_lon = round(lon + rng.uniform(-MARGEN_GRADOS, MARGEN_GRADOS), 6)
        if acepta(cand_lon, cand_lat):
            return cand_lat, cand_lon
    oeste, sur, este, norte = caja(geometria)
    for _ in range(20_000):
        cand_lon = round(rng.uniform(oeste, este), 6)
        cand_lat = round(rng.uniform(sur, norte), 6)
        if acepta(cand_lon, cand_lat):
            return cand_lat, cand_lon
    raise RuntimeError(
        "No se pudo ubicar un punto dentro del cantón y de la provincia."
    )


def _elegir_zona(rng: random.Random, zonas: list[dict]) -> dict:
    pesos = [max(1, int(z["poblacion_inec"])) for z in zonas]
    return rng.choices(zonas, weights=pesos, k=1)[0]


def _fecha_nacimiento(rng: random.Random) -> date:
    inicio = date(1945, 1, 1).toordinal()
    fin = date(2006, 12, 31).toordinal()
    return date.fromordinal(rng.randint(inicio, fin))


def _normalizar_encabezado(valor: object) -> str:
    texto = str(valor or "").strip().casefold()
    reemplazos = str.maketrans("áéíóúüñ", "aeiouun")
    return re.sub(r"[^a-z0-9]+", "_", texto.translate(reemplazos)).strip("_")


def _mapa_columnas(encabezados: list[str], alias: tuple[str, ...]) -> str | None:
    normalizados = {_normalizar_encabezado(h): h for h in encabezados}
    for candidato in alias:
        clave = _normalizar_encabezado(candidato)
        if clave in normalizados:
            return normalizados[clave]
    return None


def _leer_tabla(ruta: Path) -> list[dict[str, object]]:
    sufijo = ruta.suffix.casefold()
    if sufijo in {".xlsx", ".xlsm"}:
        from openpyxl import load_workbook

        libro = load_workbook(ruta, read_only=True, data_only=True)
        hoja = libro.active
        filas = hoja.iter_rows(values_only=True)
        encabezados = [str(c or "").strip() for c in next(filas)]
        resultado = []
        for fila in filas:
            if fila is None or all(c is None or str(c).strip() == "" for c in fila):
                continue
            resultado.append(
                {
                    encabezados[i]: fila[i] if i < len(fila) else None
                    for i in range(len(encabezados))
                }
            )
        libro.close()
        return resultado
    if sufijo == ".csv":
        with ruta.open(encoding="utf-8-sig", newline="") as archivo:
            return list(csv.DictReader(archivo))
    raise ValueError(f"Formato no soportado: {ruta}")


def _a_decimal(valor: object) -> float:
    if valor is None or valor == "":
        return 0.0
    if isinstance(valor, int | float):
        return float(valor)
    texto = str(valor).strip().replace(" ", "")
    if "," in texto and "." in texto:
        texto = texto.replace(".", "").replace(",", ".")
    elif "," in texto:
        texto = texto.replace(",", ".")
    return float(texto)


def _a_fecha(valor: object) -> date:
    if isinstance(valor, date):
        return valor
    if valor is None or valor == "":
        return FECHA_CORTE
    texto = str(valor).strip()[:10]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            from datetime import datetime

            return datetime.strptime(texto, fmt).date()
        except ValueError:
            continue
    return FECHA_CORTE


@dataclass
class Dataset:
    zonas: list[dict] = field(default_factory=list)
    sucursales: list[dict] = field(default_factory=list)
    socios: list[dict] = field(default_factory=list)
    cuentas: list[dict] = field(default_factory=list)
    dpf: list[dict] = field(default_factory=list)
    cartera: list[dict] = field(default_factory=list)
    visitas: list[dict] = field(default_factory=list)
    modo: str = "autocontenido"
    semilla: int = SEMILLA

    def como_dict(self) -> dict[str, list[dict]]:
        return {
            "ZONAS_GEOGRAFICAS": self.zonas,
            "SUCURSALES": self.sucursales,
            "SOCIOS": self.socios,
            "CUENTAS_AHORRO": self.cuentas,
            "DPF": self.dpf,
            "CARTERA_CREDITO": self.cartera,
            "VISITAS_CAMPO": self.visitas,
        }


def _zonas_base() -> list[dict]:
    catalogo = cargar_catalogo()
    zonas = []
    for item in catalogo["zonas"]:
        zonas.append(
            {
                "codigo_zona": item["codigo_zona"],
                "provincia": item["provincia"],
                "canton": item["canton"],
                "parroquia": item["parroquia"],
                "poblacion_inec": item["poblacion_inec"],
                "hogares_negocios_inec": item["hogares_negocios_inec"],
                "latitud_centroide": item["latitud_centroide"],
                "longitud_centroide": item["longitud_centroide"],
                "canton_geo": item["canton_geo"],
            }
        )
    return zonas


def _sucursales(
    zonas: list[dict],
    rng: random.Random,
    cantones: dict[tuple[str, str], dict],
    provincias: dict[str, dict],
) -> list[dict]:
    por_canton: dict[tuple[str, str], dict] = {}
    for zona in zonas:
        clave = (zona["provincia"], zona["canton"])
        actual = por_canton.get(clave)
        if actual is None or zona["poblacion_inec"] > actual["poblacion_inec"]:
            por_canton[clave] = zona
    sucursales = []
    for indice, ((provincia, canton), zona) in enumerate(
        sorted(por_canton.items()), start=1
    ):
        geometria = cantones[(provincia, zona["canton_geo"])]
        lat, lon = _punto_interior(
            rng,
            geometria,
            zona["latitud_centroide"],
            zona["longitud_centroide"],
            provincias[provincia],
        )
        sucursales.append(
            {
                "csucursal": f"SUC-{indice:03d}",
                "nombre_agencia": f"Agencia {canton}",
                "codigo_zona": zona["codigo_zona"],
                "latitud": lat,
                "longitud": lon,
            }
        )
    return sucursales


def _sucursal_de_zona(
    zona: dict, sucursales: list[dict], zonas_por_codigo: dict[str, dict]
) -> str:
    for sucursal in sucursales:
        zona_suc = zonas_por_codigo[sucursal["codigo_zona"]]
        if (
            zona_suc["provincia"] == zona["provincia"]
            and zona_suc["canton"] == zona["canton"]
        ):
            return sucursal["csucursal"]
    return sucursales[0]["csucursal"]


def _socio_sintetico(
    rng: random.Random,
    indice: int,
    zonas: list[dict],
    sucursales: list[dict],
    zonas_por_codigo: dict[str, dict],
    cantones: dict[tuple[str, str], dict],
    provincias: dict[str, dict],
) -> dict:
    zona = _elegir_zona(rng, zonas)
    geometria = cantones[(zona["provincia"], zona["canton_geo"])]
    lat, lon = _punto_interior(
        rng,
        geometria,
        zona["latitud_centroide"],
        zona["longitud_centroide"],
        provincias[zona["provincia"]],
    )
    etnia = rng.choices(ETNIAS, weights=PESOS_ETNIA[zona["provincia"]], k=1)[0]
    return {
        "numero_socio": f"SOC-{indice:06d}",
        "codigo_zona": zona["codigo_zona"],
        "latitud": lat,
        "longitud": lon,
        "genero": rng.choice(GENEROS),
        "fecha_nacimiento": _fecha_nacimiento(rng).isoformat(),
        "etnia": etnia,
        "nivel_instruccion": rng.choice(INSTRUCCION),
        "cabeza_hogar": "S" if rng.random() < 0.42 else "N",
        "recibio_capacitacion": "S" if rng.random() < 0.28 else "N",
        "csucursal": _sucursal_de_zona(zona, sucursales, zonas_por_codigo),
    }


def _cartera_y_visitas(dataset: Dataset, rng: random.Random) -> None:
    for socio in dataset.socios:
        if rng.random() < 0.55:
            saldo = round(rng.uniform(200, 18000), 2)
            tipo_mora = rng.random()
            if tipo_mora < 0.78:
                vencido, ndi, dias, estado = 0.0, 0.0, rng.randint(0, 15), "VIGENTE"
            elif tipo_mora < 0.93:
                vencido = round(saldo * rng.uniform(0.08, 0.45), 2)
                ndi, dias, estado = 0.0, rng.randint(31, 89), "VENCIDO"
            else:
                vencido = round(saldo * rng.uniform(0.05, 0.25), 2)
                ndi = round(min(saldo - vencido, saldo * rng.uniform(0.10, 0.40)), 2)
                dias, estado = rng.randint(90, 240), "NDI"
            provision = round((vencido + ndi) * rng.uniform(0.2, 1.0), 2)
            dataset.cartera.append(
                {
                    "id_credito": f"CR-{socio['numero_socio'][4:]}",
                    "numero_socio": socio["numero_socio"],
                    "csucursal": socio["csucursal"],
                    "tipo_credito": rng.choice(TIPOS_CREDITO),
                    "saldo_cartera": saldo,
                    "saldo_vencido": vencido,
                    "saldo_ndi": ndi,
                    "dias_mora": dias,
                    "provision": provision,
                    "estado_credito": estado,
                    "fecha_corte": FECHA_CORTE.isoformat(),
                }
            )
        if rng.random() < 0.35:
            resultado = rng.choice(RESULTADOS_VISITA)
            monto = (
                round(rng.uniform(100, 5000), 2) if resultado == "Colocación" else 0.0
            )
            dataset.visitas.append(
                {
                    "id_visita": f"VI-{socio['numero_socio'][4:]}",
                    "numero_socio": socio["numero_socio"],
                    "csucursal": socio["csucursal"],
                    "codigo_oficial": f"OF-{rng.randint(1, 40):03d}",
                    "fecha_visita": (
                        FECHA_CORTE - timedelta(days=rng.randint(1, 360))
                    ).isoformat(),
                    "resultado": resultado,
                    "monto_colocado": monto,
                }
            )


def _captaciones_sinteticas(dataset: Dataset, rng: random.Random) -> None:
    for socio in dataset.socios:
        if rng.random() < 0.92:
            dataset.cuentas.append(
                {
                    "id_cuenta": f"AH-{socio['numero_socio'][4:]}",
                    "numero_socio": socio["numero_socio"],
                    "csucursal": socio["csucursal"],
                    "estado_cuenta": "ACTIVA" if rng.random() < 0.9 else "INACTIVA",
                    "saldo_contable": round(rng.uniform(5, 8500), 2),
                    "fecha_corte": FECHA_CORTE.isoformat(),
                }
            )
        if rng.random() < 0.18:
            dataset.dpf.append(
                {
                    "id_dpf": f"DP-{socio['numero_socio'][4:]}",
                    "numero_socio": socio["numero_socio"],
                    "csucursal": socio["csucursal"],
                    "monto": round(rng.uniform(500, 25000), 2),
                    "estado": "VIGENTE" if rng.random() < 0.85 else "VENCIDO",
                    "fecha_corte": FECHA_CORTE.isoformat(),
                }
            )


def _id_origen(fila: dict[str, object], columna_id: str | None) -> str:
    if columna_id and fila.get(columna_id) not in (None, ""):
        return str(fila[columna_id]).strip()
    for valor in fila.values():
        if parece_identificador_personal(valor):
            return str(valor).strip()
    raise ValueError("La fila no trae cédula, RUC ni identificador de socio.")


def _anonimizar_filas(
    filas: list[dict[str, object]],
    mapa: dict[str, str],
) -> list[dict[str, object]]:
    limpias = []
    for fila in filas:
        nueva = {}
        for clave, valor in fila.items():
            encabezado = _normalizar_encabezado(clave)
            if encabezado in {_normalizar_encabezado(a) for a in ALIAS_NOMBRE}:
                continue
            if parece_identificador_personal(valor):
                origen = str(valor).strip()
                if origen not in mapa:
                    mapa[origen] = f"SOC-{len(mapa) + 1:06d}"
                nueva[clave] = mapa[origen]
            else:
                texto = "" if valor is None else str(valor)
                if extraer_identificadores(texto):
                    nueva[clave] = PATRON_DIGITOS.sub("ANON", texto)
                else:
                    nueva[clave] = valor
        limpias.append(nueva)
    return limpias


def leer_hibrido(
    ahorros: Path, dpf: Path | None
) -> tuple[list[dict], list[dict], dict[str, str]]:
    filas_ahorro = _leer_tabla(ahorros)
    filas_dpf = _leer_tabla(dpf) if dpf else []
    mapa: dict[str, str] = {}
    if filas_ahorro:
        col = _mapa_columnas(list(filas_ahorro[0]), ALIAS_ID)
        for fila in filas_ahorro:
            origen = _id_origen(fila, col)
            if origen not in mapa:
                mapa[origen] = f"SOC-{len(mapa) + 1:06d}"
    if filas_dpf:
        col = _mapa_columnas(list(filas_dpf[0]), ALIAS_ID)
        for fila in filas_dpf:
            origen = _id_origen(fila, col)
            if origen not in mapa:
                mapa[origen] = f"SOC-{len(mapa) + 1:06d}"
    return (
        _anonimizar_filas(filas_ahorro, mapa),
        _anonimizar_filas(filas_dpf, mapa),
        mapa,
    )


def generar_dataset(
    semilla: int = SEMILLA,
    socios: int = SOCIOS_DEFECTO,
    ahorros: Path | None = None,
    dpf: Path | None = None,
) -> Dataset:
    rng = random.Random(semilla)
    zonas = _zonas_base()
    cantones = cargar_cantones()
    provincias = cargar_provincias()
    sucursales = _sucursales(zonas, rng, cantones, provincias)
    zonas_por_codigo = {z["codigo_zona"]: z for z in zonas}
    dataset = Dataset(zonas=zonas, sucursales=sucursales, semilla=semilla)

    if ahorros is None:
        dataset.modo = "autocontenido"
        if socios < 1:
            raise ValueError("El número de socios debe ser positivo.")
        for indice in range(1, socios + 1):
            dataset.socios.append(
                _socio_sintetico(
                    rng,
                    indice,
                    zonas,
                    sucursales,
                    zonas_por_codigo,
                    cantones,
                    provincias,
                )
            )
        _captaciones_sinteticas(dataset, rng)
        _cartera_y_visitas(dataset, rng)
        _limpiar_auxiliares(dataset)
        verificar_dataset(dataset)
        return dataset

    dataset.modo = "hibrido"
    filas_ahorro, filas_dpf, mapa = leer_hibrido(ahorros, dpf)
    if not mapa:
        raise ValueError("Los Excel no contienen socios.")
    ids = list(mapa.values())
    tope = min(max(socios, 1), len(ids), SOCIOS_MAX_HIBRIDO)
    if len(ids) >= SOCIOS_MIN_HIBRIDO:
        tope = min(max(socios, SOCIOS_MIN_HIBRIDO), SOCIOS_MAX_HIBRIDO, len(ids))
    elegidos = ids[:tope]
    elegidos_set = set(elegidos)
    inverso = {anon: origen for origen, anon in mapa.items()}

    col_ah_id = (
        _mapa_columnas(list(filas_ahorro[0]), ALIAS_ID) if filas_ahorro else None
    )
    col_ah_saldo = (
        _mapa_columnas(list(filas_ahorro[0]), ALIAS_SALDO) if filas_ahorro else None
    )
    col_ah_estado = (
        _mapa_columnas(list(filas_ahorro[0]), ALIAS_ESTADO) if filas_ahorro else None
    )
    col_ah_fecha = (
        _mapa_columnas(list(filas_ahorro[0]), ALIAS_FECHA) if filas_ahorro else None
    )
    col_dp_id = _mapa_columnas(list(filas_dpf[0]), ALIAS_ID) if filas_dpf else None
    col_dp_monto = (
        _mapa_columnas(list(filas_dpf[0]), ALIAS_MONTO) if filas_dpf else None
    )
    col_dp_estado = (
        _mapa_columnas(list(filas_dpf[0]), ALIAS_ESTADO) if filas_dpf else None
    )
    col_dp_fecha = (
        _mapa_columnas(list(filas_dpf[0]), ALIAS_FECHA) if filas_dpf else None
    )

    for indice, numero in enumerate(elegidos, start=1):
        socio = _socio_sintetico(
            rng, indice, zonas, sucursales, zonas_por_codigo, cantones, provincias
        )
        socio["numero_socio"] = numero
        dataset.socios.append(socio)

    socio_por_id = {s["numero_socio"]: s for s in dataset.socios}
    cuenta_n = 1
    for fila in filas_ahorro:
        origen_anon = str(fila.get(col_ah_id) if col_ah_id else "").strip()
        if origen_anon not in elegidos_set:
            # Tras anonimizar, la columna id ya es SOC-XXXXXX.
            candidatos = [v for v in fila.values() if str(v).startswith("SOC-")]
            origen_anon = str(candidatos[0]) if candidatos else ""
        if origen_anon not in socio_por_id:
            continue
        socio = socio_por_id[origen_anon]
        estado = str(fila.get(col_ah_estado) or "ACTIVA").strip().upper() or "ACTIVA"
        if estado not in {"ACTIVA", "INACTIVA", "CERRADA"}:
            estado = "ACTIVA"
        dataset.cuentas.append(
            {
                "id_cuenta": f"AH-{cuenta_n:06d}",
                "numero_socio": socio["numero_socio"],
                "csucursal": socio["csucursal"],
                "estado_cuenta": estado,
                "saldo_contable": round(
                    _a_decimal(fila.get(col_ah_saldo) if col_ah_saldo else 0), 2
                ),
                "fecha_corte": _a_fecha(
                    fila.get(col_ah_fecha) if col_ah_fecha else FECHA_CORTE
                ).isoformat(),
            }
        )
        cuenta_n += 1
    dpf_n = 1
    for fila in filas_dpf:
        candidatos = [v for v in fila.values() if str(v).startswith("SOC-")]
        origen_anon = str(
            fila.get(col_dp_id) if col_dp_id else (candidatos[0] if candidatos else "")
        ).strip()
        if origen_anon not in socio_por_id:
            continue
        socio = socio_por_id[origen_anon]
        estado = str(fila.get(col_dp_estado) or "VIGENTE").strip().upper() or "VIGENTE"
        if estado not in {"VIGENTE", "VENCIDO", "CANCELADO"}:
            estado = "VIGENTE"
        dataset.dpf.append(
            {
                "id_dpf": f"DP-{dpf_n:06d}",
                "numero_socio": socio["numero_socio"],
                "csucursal": socio["csucursal"],
                "monto": round(
                    _a_decimal(fila.get(col_dp_monto) if col_dp_monto else 0), 2
                ),
                "estado": estado,
                "fecha_corte": _a_fecha(
                    fila.get(col_dp_fecha) if col_dp_fecha else FECHA_CORTE
                ).isoformat(),
            }
        )
        dpf_n += 1

    if not dataset.cuentas:
        _captaciones_sinteticas(dataset, rng)
    _cartera_y_visitas(dataset, rng)
    _limpiar_auxiliares(dataset)
    verificar_dataset(dataset)
    # El mapa de orígenes no se exporta: solo IDs anónimos.
    del inverso
    return dataset


def _limpiar_auxiliares(dataset: Dataset) -> None:
    for zona in dataset.zonas:
        zona.pop("canton_geo", None)
    for socio in dataset.socios:
        socio.pop("csucursal", None)


def par_30(cartera: Iterable[dict]) -> float | None:
    total = sum(float(f["saldo_cartera"]) for f in cartera)
    if total == 0:
        return None
    riesgo = sum(float(f["saldo_vencido"]) + float(f["saldo_ndi"]) for f in cartera)
    return riesgo / total


def verificar_dataset(dataset: Dataset) -> None:
    zonas = {z["codigo_zona"] for z in dataset.zonas}
    sucursales = {s["csucursal"] for s in dataset.sucursales}
    socios = {s["numero_socio"] for s in dataset.socios}
    if len(socios) != len(dataset.socios):
        raise RuntimeError("Hay números de socio repetidos.")
    for sucursal in dataset.sucursales:
        if sucursal["codigo_zona"] not in zonas:
            raise RuntimeError("Sucursal sin zona.")
    for socio in dataset.socios:
        if socio["codigo_zona"] not in zonas:
            raise RuntimeError("Socio sin zona.")
        if not str(socio["numero_socio"]).startswith("SOC-"):
            raise RuntimeError("El identificador de socio no está anonimizado.")
    for fila, campo_socio, campo_suc in (
        *[(c, "numero_socio", "csucursal") for c in dataset.cuentas],
        *[(d, "numero_socio", "csucursal") for d in dataset.dpf],
        *[(c, "numero_socio", "csucursal") for c in dataset.cartera],
        *[(v, "numero_socio", "csucursal") for v in dataset.visitas],
    ):
        if fila[campo_socio] not in socios or fila[campo_suc] not in sucursales:
            raise RuntimeError("Integridad referencial rota.")
    for credito in dataset.cartera:
        if (
            credito["saldo_vencido"] + credito["saldo_ndi"] - credito["saldo_cartera"]
            > 1e-6
        ):
            raise RuntimeError("Saldos de cartera incoherentes para PAR 30.")
    hallazgos = buscar_pii(dataset)
    if hallazgos:
        raise RuntimeError(f"Quedaron identificadores personales: {hallazgos[:5]}")


def buscar_pii(dataset: Dataset) -> list[str]:
    hallados: list[str] = []
    for tabla, filas in dataset.como_dict().items():
        for fila in filas:
            for valor in fila.values():
                texto = str(valor)
                if parece_identificador_personal(texto) or extraer_identificadores(
                    texto
                ):
                    hallados.append(f"{tabla}:{texto}")
    return hallados


def exportar(dataset: Dataset, directorio: Path) -> None:
    directorio.mkdir(parents=True, exist_ok=True)
    for tabla, filas in dataset.como_dict().items():
        ruta = directorio / f"{tabla.lower()}.csv"
        if not filas:
            ruta.write_text("", encoding="utf-8")
            continue
        with ruta.open("w", encoding="utf-8", newline="") as archivo:
            escritor = csv.DictWriter(archivo, fieldnames=list(filas[0]))
            escritor.writeheader()
            escritor.writerows(filas)
    sql = directorio / "carga_coac_core.sql"
    sql.write_text(a_sql(dataset), encoding="utf-8")


def _sql_literal(valor: object) -> str:
    if valor is None:
        return "NULL"
    if isinstance(valor, int | float) and not isinstance(valor, bool):
        return str(valor)
    texto = str(valor).replace("'", "''")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", texto):
        return f"DATE '{texto}'"
    return f"'{texto}'"


def a_sql(dataset: Dataset) -> str:
    lineas = [
        "-- Carga del dataset limpio de COAC_CORE. Sin cédulas ni RUC.",
        "ALTER SESSION SET CONTAINER = FREEPDB1;",
    ]
    orden = (
        "ZONAS_GEOGRAFICAS",
        "SUCURSALES",
        "SOCIOS",
        "CUENTAS_AHORRO",
        "DPF",
        "CARTERA_CREDITO",
        "VISITAS_CAMPO",
    )
    for tabla in reversed(orden):
        lineas.append(f"DELETE FROM COAC_CORE.{tabla};")
    for tabla in orden:
        filas = dataset.como_dict()[tabla]
        if not filas:
            continue
        columnas = list(filas[0])
        for fila in filas:
            valores = ", ".join(_sql_literal(fila[c]) for c in columnas)
            lineas.append(
                f"INSERT INTO COAC_CORE.{tabla} ({', '.join(columnas)}) VALUES ({valores});"
            )
    lineas.append("COMMIT;")
    return "\n".join(lineas) + "\n"


def cargar_oracle(dataset: Dataset, dsn: str, usuario: str, clave: str) -> None:
    try:
        import oracledb
    except ImportError as exc:
        raise RuntimeError("Instale oracledb para cargar Oracle en modo thin.") from exc

    conexion = oracledb.connect(user=usuario, password=clave, dsn=dsn)
    try:
        cursor = conexion.cursor()
        for tabla in (
            "VISITAS_CAMPO",
            "CARTERA_CREDITO",
            "DPF",
            "CUENTAS_AHORRO",
            "SOCIOS",
            "SUCURSALES",
            "ZONAS_GEOGRAFICAS",
        ):
            cursor.execute(f"DELETE FROM {tabla}")
        for tabla, filas in dataset.como_dict().items():
            if not filas:
                continue
            columnas = list(filas[0])
            marcas = ", ".join(f":{i + 1}" for i in range(len(columnas)))
            sql = f"INSERT INTO {tabla} ({', '.join(columnas)}) VALUES ({marcas})"
            lote = []
            for fila in filas:
                valores = []
                for columna in columnas:
                    valor = fila[columna]
                    if isinstance(valor, str) and re.fullmatch(
                        r"\d{4}-\d{2}-\d{2}", valor
                    ):
                        valores.append(date.fromisoformat(valor))
                    else:
                        valores.append(valor)
                lote.append(valores)
            cursor.executemany(sql, lote)
        conexion.commit()
    finally:
        conexion.close()


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Dataset híbrido limpio de COAC_CORE (HU-84)."
    )
    parser.add_argument(
        "--ahorros",
        type=Path,
        help="Excel o CSV de ahorros de la COAC. No se versiona.",
    )
    parser.add_argument(
        "--dpf", type=Path, help="Excel o CSV de DPF de la COAC. No se versiona."
    )
    parser.add_argument(
        "--socios",
        type=int,
        default=SOCIOS_DEFECTO,
        help="Socios a generar o muestrear.",
    )
    parser.add_argument("--semilla", type=int, default=SEMILLA)
    parser.add_argument(
        "--exportar", type=Path, help="Directorio de CSV y SQL limpios."
    )
    parser.add_argument(
        "--cargar-oracle", action="store_true", help="Inserta el dataset en COAC_CORE."
    )
    parser.add_argument(
        "--dsn", default=os.environ.get("ORACLE_DSN", "localhost:1521/FREEPDB1")
    )
    parser.add_argument("--usuario", default=os.environ.get("ORACLE_USER", "COAC_CORE"))
    parser.add_argument("--clave", default=os.environ.get("COAC_CORE_PASSWORD", ""))
    return parser


def main(argv: list[str] | None = None) -> None:
    args = construir_parser().parse_args(argv)
    if args.dpf and not args.ahorros:
        raise SystemExit("El modo híbrido pide --ahorros; --dpf es complementario.")
    dataset = generar_dataset(args.semilla, args.socios, args.ahorros, args.dpf)
    indicador = par_30(dataset.cartera)
    print(
        f"Modo {dataset.modo}: {len(dataset.socios)} socios, "
        f"{len(dataset.cartera)} créditos, PAR 30="
        + ("sin cartera" if indicador is None else f"{indicador:.4f}")
    )
    if args.exportar:
        exportar(dataset, args.exportar)
        print(f"Exportado en {args.exportar}")
    if args.cargar_oracle:
        if not args.clave:
            raise SystemExit("Defina COAC_CORE_PASSWORD o --clave para cargar Oracle.")
        cargar_oracle(dataset, args.dsn, args.usuario, args.clave)
        print("Carga en Oracle COAC_CORE completada.")


if __name__ == "__main__":
    main()
