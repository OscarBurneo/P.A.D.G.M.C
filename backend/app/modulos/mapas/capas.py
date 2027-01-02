"""Capas reales de Mora (PAR 30) y Accesibilidad a crédito por zona.

Leen el corte de HU-85 en PostGIS (`coac_zonas`, `coac_cartera`,
`coac_socios`, `coac_sucursales`). La respuesta es agregada: no incluye
número de socio, cédula, RUC ni otros datos personales.

PAR 30 de una zona = (suma de saldo_vencido + suma de saldo_ndi) / suma de
saldo_cartera. Si la cartera total es cero o no hay créditos, el valor es
nulo y la zona se marca «Sin dato». Un 0 % solo sale cuando hay cartera y
el numerador es cero.

Accesibilidad a crédito (índice 0–100, mayor = más oportunidad de colocar
crédito). Los tres componentes se normalizan a 0–1 y se promedian:

1. Captación sin crédito: socios con ahorro o DPF activo y sin crédito
   vigente, dividido para los socios de la zona.
2. Brecha de penetración: 1 − min(1, socios / población INEC 2022).
3. Distancia a agencia: min(1, km a la sucursal más cercana / 15).

Si falta un componente (sin socios, población INEC no positiva, sin
centroide o sin sucursales), la zona queda «Sin dato».
"""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modulos.analitica.indice import version_de_datos
from app.modulos.cobertura.datos import normalizar
from app.modulos.mapas.filtros import VERSION_CATALOGO_FILTROS, Seleccion

DISTANCIA_REFERENCIA_KM = 15.0
_PATRONES = ("puntos", "rayas", "diagonal", "solido")
_ETIQUETAS = ("Bajo", "Medio", "Alto", "Muy alto")
_CAMPOS_PERSONALES = (
    "cedula",
    "ruc",
    "numero_socio",
    "identificador_socio",
    "nombre",
    "correo",
    "fecha_nacimiento",
)


def par_30(saldo_vencido: object, saldo_ndi: object, saldo_cartera: object) -> float | None:
    """PAR 30 en porcentaje. Cartera nula o no positiva → None, nunca 0 %."""

    cartera = _numero(saldo_cartera)
    if cartera is None or cartera <= 0:
        return None
    vencido = _numero(saldo_vencido) or 0.0
    ndi = _numero(saldo_ndi) or 0.0
    return round(100.0 * (vencido + ndi) / cartera, 2)


def componente_captacion(socios_sin_credito: object, socios: object) -> float | None:
    total = _entero(socios)
    if total is None or total <= 0:
        return None
    cubiertos = max(0, _entero(socios_sin_credito) or 0)
    return min(1.0, cubiertos / total)


def componente_brecha(socios: object, poblacion_inec: object) -> float | None:
    poblacion = _entero(poblacion_inec)
    if poblacion is None or poblacion <= 0:
        return None
    total = max(0, _entero(socios) or 0)
    penetracion = min(1.0, total / poblacion)
    return round(1.0 - penetracion, 6)


def componente_cobertura(distancia_km: object) -> float | None:
    distancia = _numero(distancia_km)
    if distancia is None or distancia < 0:
        return None
    return min(1.0, distancia / DISTANCIA_REFERENCIA_KM)


def indice_accesibilidad(
    captacion: float | None,
    brecha: float | None,
    cobertura: float | None,
) -> float | None:
    if captacion is None or brecha is None or cobertura is None:
        return None
    return round(100.0 * (captacion + brecha + cobertura) / 3.0, 2)


def capa_indicador(db: Session, seleccion: Seleccion, indicador: str) -> dict:
    if indicador == "mora":
        zonas = _zonas_mora(db, seleccion)
        return _respuesta(
            db,
            seleccion,
            indicador="mora",
            regla="PAR 30 = (Vencido + NDI) / Cartera Total",
            definicion=(
                "PAR 30 por zona (parroquia) con la cartera sincronizada desde Oracle. "
                "PAR 30 = (saldo vencido + saldo NDI) / saldo de cartera. "
                "Si la cartera total es cero o no hay créditos, la zona es «Sin dato» y no mora 0 %."
            ),
            zonas=zonas,
            leyenda=_leyenda_mora(zonas),
            cortes=(5.0, 10.0, 20.0, 100.0),
        )
    zonas = _zonas_acceso(db, seleccion)
    return _respuesta(
        db,
        seleccion,
        indicador="acceso",
        regla=(
            "Índice 0–100 = 100 × promedio de captación sin crédito, "
            "brecha de penetración INEC 2022 y distancia a agencia / 15 km"
        ),
        definicion=(
            "Índice de accesibilidad a crédito por zona, de 0 a 100. "
            "Promedia tres componentes normalizados: socios con ahorro o DPF activo y sin crédito vigente; "
            "brecha de penetración frente a la población del Censo INEC 2022; "
            f"y distancia a la sucursal más cercana, saturada en {DISTANCIA_REFERENCIA_KM:.0f} km. "
            "Un valor alto indica más oportunidad de colocar crédito. "
            "Si falta un componente, la zona es «Sin dato»."
        ),
        zonas=zonas,
        leyenda=_leyenda_acceso(zonas),
        cortes=(25.0, 50.0, 75.0, 100.0),
    )


def _respuesta(
    db: Session,
    seleccion: Seleccion,
    *,
    indicador: str,
    regla: str,
    definicion: str,
    zonas: list[dict],
    leyenda: dict,
    cortes: tuple[float, float, float, float],
) -> dict:
    celdas = [
        _celda(zona, cortes) for zona in zonas if zona.get("longitud") is not None and zona.get("latitud") is not None
    ]
    con_dato = [zona for zona in zonas if not zona["sin_dato"]]
    cuerpo = {
        "indicador": indicador,
        "sintetico": False,
        "regla": regla,
        "definicion": definicion,
        "total_registros": len(con_dato),
        "total_zonas": len(zonas),
        "zonas_sin_dato": sum(1 for zona in zonas if zona["sin_dato"]),
        "celdas": celdas,
        "zonas": zonas,
        "version_datos": version_de_datos(db),
        "version_catalogo_filtros": VERSION_CATALOGO_FILTROS,
        "filtros_activos": seleccion.activos(),
        "seleccion_vacia": len(zonas) == 0,
        "leyenda": leyenda,
        "nota": "Esta respuesta no incluye la posición de cada socio ni datos personales.",
    }
    _exigir_sin_datos_personales(cuerpo)
    return cuerpo


def _celda(zona: dict, cortes: tuple[float, float, float, float]) -> dict:
    valor = zona["valor"]
    sin_dato = bool(zona["sin_dato"])
    return {
        "longitud": float(zona["longitud"]),
        "latitud": float(zona["latitud"]),
        "peso": 0.0 if sin_dato or valor is None else float(valor),
        "valor": valor,
        "sin_dato": sin_dato,
        "etiqueta": zona["etiqueta"],
        "tramo": "sin_dato" if sin_dato or valor is None else _tramo(float(valor), cortes),
        "codigo_zona": zona["codigo_zona"],
        "parroquia": zona["parroquia"],
        "canton": zona["canton"],
        "provincia": zona["provincia"],
    }


def _tramo(valor: float, cortes: tuple[float, float, float, float]) -> str:
    if valor <= cortes[0]:
        return "bajo"
    if valor <= cortes[1]:
        return "medio"
    if valor <= cortes[2]:
        return "alto"
    return "muy_alto"


def _zonas_mora(db: Session, seleccion: Seleccion) -> list[dict]:
    filtro_zona, params = _predicado_zona(seleccion, incluir_agencia=True, incluir_fecha=False)
    filtro_cartera, params_cartera = _predicado_cartera(seleccion)
    params = {**params, **params_cartera}
    extra_zona = f" AND ({filtro_zona})" if filtro_zona else ""
    extra_cartera = f" AND ({filtro_cartera})" if filtro_cartera else ""
    filas = db.execute(
        text(
            f"""
            SELECT
                z.codigo_zona,
                z.provincia,
                z.canton,
                z.parroquia,
                {_SQL_LONGITUD} AS longitud,
                {_SQL_LATITUD} AS latitud,
                COALESCE(SUM(c.saldo_cartera), 0) AS saldo_cartera,
                COALESCE(SUM(c.saldo_vencido), 0) AS saldo_vencido,
                COALESCE(SUM(c.saldo_ndi), 0) AS saldo_ndi,
                COUNT(c.id_credito) AS creditos
            FROM coac_zonas z
            LEFT JOIN coac_cartera c
              ON c.codigo_zona = z.codigo_zona{extra_cartera}
            WHERE TRUE{extra_zona}
            GROUP BY z.codigo_zona, z.provincia, z.canton, z.parroquia,
                     z.longitud_centroide, z.latitud_centroide
            ORDER BY z.provincia, z.canton, z.parroquia, z.codigo_zona
            """
        ),
        params,
    ).all()
    salida = []
    for fila in filas:
        valor = par_30(fila.saldo_vencido, fila.saldo_ndi, fila.saldo_cartera)
        if int(fila.creditos or 0) == 0:
            valor = None
        salida.append(
            _zona_publica(
                fila,
                valor=valor,
                unidad="%",
                extra={
                    "saldo_cartera": float(fila.saldo_cartera or 0),
                    "saldo_vencido": float(fila.saldo_vencido or 0),
                    "saldo_ndi": float(fila.saldo_ndi or 0),
                    "creditos": int(fila.creditos or 0),
                    "par_30": valor,
                },
            )
        )
    return salida


def _zonas_acceso(db: Session, seleccion: Seleccion) -> list[dict]:
    filtro_zona, params = _predicado_zona(seleccion, incluir_agencia=True, incluir_fecha=False)
    extra_zona = f" AND ({filtro_zona})" if filtro_zona else ""
    filas = db.execute(
        text(
            f"""
            SELECT
                z.codigo_zona,
                z.provincia,
                z.canton,
                z.parroquia,
                z.poblacion_inec,
                {_SQL_LONGITUD} AS longitud,
                {_SQL_LATITUD} AS latitud,
                COALESCE(s.socios, 0) AS socios,
                COALESCE(s.captacion_sin_credito, 0) AS captacion_sin_credito,
                CASE
                    WHEN {_SQL_LONGITUD} IS NULL OR {_SQL_LATITUD} IS NULL THEN NULL
                    WHEN NOT EXISTS (SELECT 1 FROM coac_sucursales) THEN NULL
                    ELSE (
                        SELECT MIN(
                            ST_Distance(
                                ST_SetSRID(ST_MakePoint({_SQL_LONGITUD}, {_SQL_LATITUD}), 4326)::geography,
                                u.geom::geography
                            )
                        ) / 1000.0
                        FROM coac_sucursales u
                        WHERE u.geom IS NOT NULL
                    )
                END AS distancia_km
            FROM coac_zonas z
            LEFT JOIN (
                SELECT
                    codigo_zona,
                    COUNT(*) AS socios,
                    COUNT(*) FILTER (
                        WHERE (tiene_ahorro_activo = 'S' OR tiene_dpf_activo = 'S')
                          AND tiene_credito_vigente = 'N'
                    ) AS captacion_sin_credito
                FROM coac_socios
                GROUP BY codigo_zona
            ) s ON s.codigo_zona = z.codigo_zona
            WHERE TRUE{extra_zona}
            ORDER BY z.provincia, z.canton, z.parroquia, z.codigo_zona
            """
        ),
        params,
    ).all()
    salida = []
    for fila in filas:
        captacion = componente_captacion(fila.captacion_sin_credito, fila.socios)
        brecha = componente_brecha(fila.socios, fila.poblacion_inec)
        cobertura = componente_cobertura(fila.distancia_km)
        valor = indice_accesibilidad(captacion, brecha, cobertura)
        salida.append(
            _zona_publica(
                fila,
                valor=valor,
                unidad="",
                extra={
                    "socios": int(fila.socios or 0),
                    "socios_captacion_sin_credito": int(fila.captacion_sin_credito or 0),
                    "poblacion_inec": int(fila.poblacion_inec or 0),
                    "distancia_km": None if fila.distancia_km is None else round(float(fila.distancia_km), 3),
                    "componente_captacion": None if captacion is None else round(captacion, 4),
                    "componente_brecha": None if brecha is None else round(brecha, 4),
                    "componente_cobertura": None if cobertura is None else round(cobertura, 4),
                    "indice_accesibilidad": valor,
                },
            )
        )
    return salida


def _zona_publica(fila, *, valor: float | None, unidad: str, extra: dict) -> dict:
    sin_dato = valor is None
    if sin_dato:
        etiqueta = "Sin dato"
    elif unidad == "%":
        etiqueta = f"{valor:.2f} %"
    else:
        etiqueta = f"{valor:.2f}"
    return {
        "codigo_zona": str(fila.codigo_zona),
        "provincia": str(fila.provincia or ""),
        "canton": str(fila.canton or ""),
        "parroquia": str(fila.parroquia or ""),
        "longitud": None if fila.longitud is None else float(fila.longitud),
        "latitud": None if fila.latitud is None else float(fila.latitud),
        "valor": valor,
        "sin_dato": sin_dato,
        "etiqueta": etiqueta,
        **extra,
    }


_SQL_LONGITUD = """
COALESCE(
    z.longitud_centroide,
    (SELECT AVG(ST_X(so.geom)) FROM coac_socios so WHERE so.codigo_zona = z.codigo_zona),
    (SELECT AVG(su.longitud) FROM coac_sucursales su WHERE su.codigo_zona = z.codigo_zona)
)
"""

_SQL_LATITUD = """
COALESCE(
    z.latitud_centroide,
    (SELECT AVG(ST_Y(so.geom)) FROM coac_socios so WHERE so.codigo_zona = z.codigo_zona),
    (SELECT AVG(su.latitud) FROM coac_sucursales su WHERE su.codigo_zona = z.codigo_zona)
)
"""


def predicado_zona(
    seleccion: Seleccion,
    *,
    incluir_agencia: bool,
    incluir_fecha: bool,
) -> tuple[str, dict[str, object]]:
    """Filtro geográfico de zonas COAC. Lo reutilizan las capas y los KPI del Dashboard."""

    return _predicado_zona(
        seleccion,
        incluir_agencia=incluir_agencia,
        incluir_fecha=incluir_fecha,
    )


def predicado_cartera(seleccion: Seleccion) -> tuple[str, dict[str, object]]:
    """Filtro de cartera COAC (agencia y fecha de corte)."""

    return _predicado_cartera(seleccion)


def exigir_sin_datos_personales(cuerpo: object) -> None:
    """La respuesta agregada no puede incluir cédula, RUC ni identificadores de socio."""

    _exigir_sin_datos_personales(cuerpo)


def _predicado_zona(
    seleccion: Seleccion,
    *,
    incluir_agencia: bool,
    incluir_fecha: bool,
) -> tuple[str, dict[str, object]]:
    if seleccion.vacia:
        return "", {}
    partes: list[str] = []
    params: dict[str, object] = {}
    if seleccion.provincias:
        partes.append(_disyuncion_normalizada("z.provincia", "prov", seleccion.provincias, params))
    if seleccion.cantones:
        partes.append(_disyuncion_normalizada("z.canton", "canton", seleccion.cantones, params))
    if seleccion.zonas:
        comparaciones = []
        for indice, zona in enumerate(seleccion.zonas):
            comparaciones.append(f"(cob.codigo = :zona_{indice} OR lim.nombre_clave = :zona_{indice})")
            params[f"zona_{indice}"] = zona
        partes.append(
            "EXISTS ("
            "SELECT 1 FROM limites_provinciales lim "
            "LEFT JOIN cobertura_provincial cob ON cob.limite_id = lim.id "
            f"WHERE {_SQL_LONGITUD} IS NOT NULL AND {_SQL_LATITUD} IS NOT NULL "
            "AND ST_Intersects("
            "lim.geometria, "
            f"ST_SetSRID(ST_MakePoint({_SQL_LONGITUD}, {_SQL_LATITUD}), 4326)"
            ") "
            f"AND ({' OR '.join(comparaciones)})"
            ")"
        )
    if incluir_agencia and seleccion.agencias:
        partes.append(
            "EXISTS ("
            "SELECT 1 FROM coac_sucursales ag "
            "WHERE ag.codigo_zona = z.codigo_zona AND ("
            + _disyuncion_agencia("ag.nombre_agencia", seleccion.agencias, params)
            + ")"
            ")"
        )
    if incluir_fecha and (seleccion.fecha_desde or seleccion.fecha_hasta):
        # Las zonas no tienen fecha propia; el recorte temporal se aplica a la cartera.
        pass
    return " AND ".join(f"({parte})" for parte in partes), params


def _predicado_cartera(seleccion: Seleccion) -> tuple[str, dict[str, object]]:
    partes: list[str] = []
    params: dict[str, object] = {}
    if seleccion.agencias:
        partes.append(
            "EXISTS ("
            "SELECT 1 FROM coac_sucursales ag "
            "WHERE ag.csucursal = c.csucursal AND ("
            + _disyuncion_agencia("ag.nombre_agencia", seleccion.agencias, params)
            + ")"
            ")"
        )
    if seleccion.fecha_desde:
        partes.append("c.fecha_corte >= :fecha_desde")
        params["fecha_desde"] = seleccion.fecha_desde
    if seleccion.fecha_hasta:
        partes.append("c.fecha_corte <= :fecha_hasta")
        params["fecha_hasta"] = seleccion.fecha_hasta
    return " AND ".join(f"({parte})" for parte in partes), params


def _disyuncion_normalizada(columna: str, prefijo: str, valores: tuple[str, ...], params: dict) -> str:
    partes = []
    for indice, valor in enumerate(valores):
        clave = f"{prefijo}_{indice}"
        partes.append(f"lower(translate({columna}, 'ÁÉÍÓÚÜÑáéíóúüñ', 'AEIOUUNAEIOUUN')) = :{clave}")
        params[clave] = normalizar(valor)
    return "(" + " OR ".join(partes) + ")"


def _disyuncion_agencia(columna: str, valores: tuple[str, ...], params: dict) -> str:
    partes = []
    for indice, valor in enumerate(valores):
        clave = f"agencia_{indice}"
        partes.append(f"lower(btrim({columna})) = :{clave}")
        params[clave] = valor.strip().casefold()
    return " OR ".join(partes)


def _leyenda_mora(zonas: list[dict]) -> dict:
    hay_dato = any(not zona["sin_dato"] for zona in zonas)
    return {
        "variable": "Mora (PAR 30)",
        "unidad": "porcentaje de la cartera de la zona",
        "significado": (
            "El color muestra el PAR 30 de cada zona: (vencido + NDI) / cartera total. "
            "Un 0 % significa que hay cartera y no hay saldo vencido ni NDI. "
            "«Sin dato» es otra clase: la zona no tiene cartera o el total es cero."
        ),
        "cero": "PAR 30 de 0 %: la zona tiene cartera total mayor que cero y el numerador es cero.",
        "ausencia": "No hay zonas sincronizadas para esta selección. No equivale a mora 0 %.",
        "ausencia_datos": not zonas,
        "sin_dato": (
            "Sin dato: la cartera total de la zona es cero o no hay créditos sincronizados. No se dibuja como mora 0 %."
        ),
        "hay_sin_dato": any(zona["sin_dato"] for zona in zonas),
        "intervalos": _intervalos_fijos((5, 10, 20, 100), "%") if hay_dato else [],
        "escala": (
            "Escala fija de PAR 30: Bajo 0–5 %, Medio más de 5–10 %, Alto más de 10–20 %, "
            "Muy alto más de 20 %. «Sin dato» usa un círculo gris y no entra en esas franjas."
        ),
    }


def _leyenda_acceso(zonas: list[dict]) -> dict:
    hay_dato = any(not zona["sin_dato"] for zona in zonas)
    return {
        "variable": "Accesibilidad a crédito",
        "unidad": "índice de 0 a 100",
        "significado": (
            "El índice promedia tres componentes de 0 a 1: socios con ahorro o DPF activo y sin crédito vigente; "
            "brecha de penetración frente a la población INEC 2022; "
            f"y distancia a la sucursal más cercana, saturada en {DISTANCIA_REFERENCIA_KM:.0f} km. "
            "Un valor alto indica más oportunidad de colocar crédito."
        ),
        "cero": "Índice 0: los tres componentes están en cero. No es «Sin dato».",
        "ausencia": "No hay zonas sincronizadas para esta selección. No equivale al índice 0.",
        "ausencia_datos": not zonas,
        "sin_dato": (
            "Sin dato: falta algún componente (sin socios, población INEC no positiva, "
            "sin centroide o sin sucursales). No se dibuja como índice 0."
        ),
        "hay_sin_dato": any(zona["sin_dato"] for zona in zonas),
        "intervalos": _intervalos_fijos((25, 50, 75, 100), "puntos") if hay_dato else [],
        "escala": (
            "Escala fija del índice: Bajo 0–25, Medio más de 25–50, Alto más de 50–75, "
            "Muy alto más de 75–100. «Sin dato» usa un círculo gris y no entra en esas franjas."
        ),
    }


def _intervalos_fijos(cortes: tuple[int, int, int, int], unidad: str) -> list[dict]:
    inicio = 0
    salida = []
    for indice, fin in enumerate(cortes):
        etiqueta = _ETIQUETAS[indice]
        salida.append(
            {
                "etiqueta": etiqueta,
                "desde": inicio,
                "hasta": fin,
                "patron": _PATRONES[indice],
                "significado": f"{etiqueta}: de {inicio} a {fin} {unidad} en esta capa.",
            }
        )
        inicio = fin
    return salida


def _exigir_sin_datos_personales(cuerpo: object) -> None:
    if isinstance(cuerpo, dict):
        for clave, valor in cuerpo.items():
            if str(clave).casefold() in _CAMPOS_PERSONALES:
                raise RuntimeError(f"La capa agregada no puede incluir el campo personal «{clave}».")
            _exigir_sin_datos_personales(valor)
        return
    if isinstance(cuerpo, list):
        for item in cuerpo:
            _exigir_sin_datos_personales(item)


def _numero(valor: object) -> float | None:
    if valor is None or valor == "":
        return None
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None


def _entero(valor: object) -> int | None:
    numero = _numero(valor)
    if numero is None:
        return None
    return int(numero)
