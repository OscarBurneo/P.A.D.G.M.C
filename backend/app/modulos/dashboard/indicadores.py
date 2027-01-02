"""KPI prioritarios de Negocios y visitas de campo (HU-88 / PDGMC-105).

Leen el corte de HU-85 en PostGIS. Reutilizan `par_30` de HU-86.
La respuesta es agregada: no incluye número de socio, cédula, RUC ni
otros datos personales. Un KPI sin base de cálculo sale «Sin dato»
(`valor` nulo), nunca como cero.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modulos.analitica.indice import version_de_datos
from app.modulos.cobertura.datos import normalizar
from app.modulos.dashboard.formulas import abreviatura_mes
from app.modulos.mapas.capas import (
    exigir_sin_datos_personales,
    par_30,
    predicado_cartera,
    predicado_zona,
)
from app.modulos.mapas.filtros import VERSION_CATALOGO_FILTROS, Seleccion

FORMULA_PAR_30 = "PAR 30 = (Vencido + NDI) / Cartera Total"
FORMULA_CAPTACIONES_AHORROS = "Captaciones de ahorros = suma de saldo_ahorros de los socios filtrados"
FORMULA_CAPTACIONES_DPF = "Captaciones DPF = suma de monto_dpf de los socios filtrados"
FORMULA_CARTERA_TOTAL = "Cartera Total = suma de saldo_cartera de los créditos filtrados"
FORMULA_MICROCREDITO = "Microcrédito = suma de saldo_cartera de los créditos cuyo tipo_credito es Microcrédito"
FORMULA_MUJERES_CREDITO = "Mujeres con crédito = socias con género femenino y tiene_credito_vigente = S"
FORMULA_MUJERES_CAPACITACION = "Mujeres con capacitación = socias con género femenino y recibio_capacitacion = S"
FORMULA_CUMPLIMIENTO = "Cumplimiento de visitas = visitas con resultado distinto de «No ubicado» / total de visitas"
FORMULA_CONVERSION = (
    "Conversión de visitas = visitas con resultado «Colocación» o «Colocado», "
    "o con monto_colocado > 0, / total de visitas"
)
FORMULA_DIAS_VISITA = "Días desde la última visita = fecha de referencia − máxima fecha_visita"

_SIN_CAPACITACION = (
    "El corte sincronizado no trae datos de capacitación (recibio_capacitacion vacío). "
    "No se inventan valores: el KPI queda «Sin dato»."
)
_SIN_GENERO = "El corte sincronizado no trae género informado. El KPI queda «Sin dato»."
_SIN_SOCIOS = "No hay socios sincronizados para esta selección."
_SIN_CARTERA = "No hay créditos sincronizados para esta selección."
_SIN_CARTERA_CERO = "La cartera total es cero o no hay créditos. PAR 30 queda «Sin dato», igual que en HU-86."
_SIN_VISITAS = "No hay visitas de campo sincronizadas para esta selección."


def indicadores(db: Session, seleccion: Seleccion, hoy: date | None = None) -> dict:
    dia = hoy or date.today()
    cartera = _agregar_cartera(db, seleccion)
    socios = _agregar_socios(db, seleccion)
    visitas = _agregar_visitas(db, seleccion)
    kpis = {
        "par_30": _kpi_par_30(cartera),
        "captaciones_ahorros": _kpi_captacion(socios, "ahorros"),
        "captaciones_dpf": _kpi_captacion(socios, "dpf"),
        "cartera_total": _kpi_cartera_total(cartera),
        "microcredito": _kpi_microcredito(cartera),
        "mujeres_con_credito": _kpi_mujeres_credito(socios),
        "mujeres_con_capacitacion": _kpi_mujeres_capacitacion(socios),
        "cumplimiento_visitas": _kpi_cumplimiento(visitas),
        "conversion_visitas": _kpi_conversion(visitas),
        "dias_ultima_visita": _kpi_dias_visita(visitas, dia),
    }
    cuerpo = {
        "version_datos": version_de_datos(db),
        "version_catalogo_filtros": VERSION_CATALOGO_FILTROS,
        "filtros_activos": seleccion.activos(),
        "fecha_referencia": dia.isoformat(),
        "kpis": kpis,
        "series": {
            "par_30": _serie_cartera(db, seleccion, "par_30"),
            "cartera_total": _serie_cartera(db, seleccion, "cartera_total"),
            "microcredito": _serie_cartera(db, seleccion, "microcredito"),
            "captaciones_ahorros": _serie_corte(kpis["captaciones_ahorros"]),
            "captaciones_dpf": _serie_corte(kpis["captaciones_dpf"]),
            "mujeres_con_credito": _serie_corte(kpis["mujeres_con_credito"]),
            "mujeres_con_capacitacion": _serie_corte(kpis["mujeres_con_capacitacion"]),
            "cumplimiento_visitas": _serie_visitas(db, seleccion, "cumplimiento"),
            "conversion_visitas": _serie_visitas(db, seleccion, "conversion"),
            "dias_ultima_visita": _serie_visitas(db, seleccion, "dias", dia),
        },
        "definiciones": {
            "par_30": FORMULA_PAR_30,
            "captaciones_ahorros": FORMULA_CAPTACIONES_AHORROS,
            "captaciones_dpf": FORMULA_CAPTACIONES_DPF,
            "cartera_total": FORMULA_CARTERA_TOTAL,
            "microcredito": FORMULA_MICROCREDITO,
            "mujeres_con_credito": FORMULA_MUJERES_CREDITO,
            "mujeres_con_capacitacion": FORMULA_MUJERES_CAPACITACION,
            "cumplimiento_visitas": FORMULA_CUMPLIMIENTO,
            "conversion_visitas": FORMULA_CONVERSION,
            "dias_ultima_visita": FORMULA_DIAS_VISITA,
        },
        "nota": (
            "Los KPI se calculan sobre el corte sincronizado de Oracle hacia PostGIS. "
            "Esta respuesta no incluye identificadores personales. "
            "Captaciones y mujeres son un corte puntual: el sincronizado no trae fecha propia "
            "en esas columnas, así que su serie muestra el valor del filtro activo."
        ),
    }
    exigir_sin_datos_personales(cuerpo)
    return cuerpo


def _kpi_par_30(cartera: dict) -> dict:
    if cartera["creditos"] <= 0:
        return _sin_dato("%", FORMULA_PAR_30, _SIN_CARTERA)
    valor = par_30(cartera["saldo_vencido"], cartera["saldo_ndi"], cartera["saldo_cartera"])
    if valor is None:
        return _sin_dato("%", FORMULA_PAR_30, _SIN_CARTERA_CERO)
    return _con_dato(valor, "%", FORMULA_PAR_30, f"{valor:.2f} %")


def _kpi_captacion(socios: dict, tipo: str) -> dict:
    formula = FORMULA_CAPTACIONES_AHORROS if tipo == "ahorros" else FORMULA_CAPTACIONES_DPF
    if socios["socios"] <= 0:
        return _sin_dato("USD", formula, _SIN_SOCIOS)
    valor = socios["saldo_ahorros"] if tipo == "ahorros" else socios["monto_dpf"]
    return _con_dato(round(valor, 2), "USD", formula, _etiqueta_monto(valor))


def _kpi_cartera_total(cartera: dict) -> dict:
    if cartera["creditos"] <= 0:
        return _sin_dato("USD", FORMULA_CARTERA_TOTAL, _SIN_CARTERA)
    valor = round(cartera["saldo_cartera"], 2)
    return _con_dato(valor, "USD", FORMULA_CARTERA_TOTAL, _etiqueta_monto(valor))


def _kpi_microcredito(cartera: dict) -> dict:
    if cartera["creditos"] <= 0:
        return _sin_dato("USD", FORMULA_MICROCREDITO, _SIN_CARTERA)
    valor = round(cartera["saldo_microcredito"], 2)
    return _con_dato(valor, "USD", FORMULA_MICROCREDITO, _etiqueta_monto(valor))


def _kpi_mujeres_credito(socios: dict) -> dict:
    if socios["socios"] <= 0:
        return _sin_dato("socias", FORMULA_MUJERES_CREDITO, _SIN_SOCIOS)
    if socios["con_genero"] <= 0:
        return _sin_dato("socias", FORMULA_MUJERES_CREDITO, _SIN_GENERO)
    valor = socios["mujeres_credito"]
    return _con_dato(valor, "socias", FORMULA_MUJERES_CREDITO, str(valor))


def _kpi_mujeres_capacitacion(socios: dict) -> dict:
    if socios["socios"] <= 0:
        return _sin_dato("socias", FORMULA_MUJERES_CAPACITACION, _SIN_SOCIOS)
    if socios["con_genero"] <= 0:
        return _sin_dato("socias", FORMULA_MUJERES_CAPACITACION, _SIN_GENERO)
    if socios["con_capacitacion"] <= 0:
        return _sin_dato("socias", FORMULA_MUJERES_CAPACITACION, _SIN_CAPACITACION)
    valor = socios["mujeres_capacitacion"]
    return _con_dato(valor, "socias", FORMULA_MUJERES_CAPACITACION, str(valor))


def _kpi_cumplimiento(visitas: dict) -> dict:
    if visitas["visitas"] <= 0:
        return _sin_dato("%", FORMULA_CUMPLIMIENTO, _SIN_VISITAS)
    valor = round(100.0 * visitas["cumplidas"] / visitas["visitas"], 2)
    return _con_dato(valor, "%", FORMULA_CUMPLIMIENTO, f"{valor:.2f} %")


def _kpi_conversion(visitas: dict) -> dict:
    if visitas["visitas"] <= 0:
        return _sin_dato("%", FORMULA_CONVERSION, _SIN_VISITAS)
    valor = round(100.0 * visitas["convertidas"] / visitas["visitas"], 2)
    return _con_dato(valor, "%", FORMULA_CONVERSION, f"{valor:.2f} %")


def _kpi_dias_visita(visitas: dict, hoy: date) -> dict:
    if visitas["visitas"] <= 0 or visitas["ultima"] is None:
        return _sin_dato("días", FORMULA_DIAS_VISITA, _SIN_VISITAS)
    valor = (hoy - visitas["ultima"]).days
    return _con_dato(valor, "días", FORMULA_DIAS_VISITA, f"{valor} días")


def _agregar_cartera(db: Session, seleccion: Seleccion) -> dict:
    filtro_zona, params_zona = predicado_zona(seleccion, incluir_agencia=False, incluir_fecha=False)
    filtro_cartera, params_cartera = predicado_cartera(seleccion)
    extra_geo, params_geo = _predicado_geo_fila(seleccion, "c")
    params = {**params_zona, **params_cartera, **params_geo}
    condiciones = ["TRUE"]
    if filtro_zona:
        condiciones.append(f"({filtro_zona})")
    if filtro_cartera:
        condiciones.append(f"({filtro_cartera})")
    if extra_geo:
        condiciones.append(f"({extra_geo})")
    fila = db.execute(
        text(
            f"""
            SELECT
                COUNT(c.id_credito) AS creditos,
                COALESCE(SUM(c.saldo_cartera), 0) AS saldo_cartera,
                COALESCE(SUM(c.saldo_vencido), 0) AS saldo_vencido,
                COALESCE(SUM(c.saldo_ndi), 0) AS saldo_ndi,
                COALESCE(SUM(c.saldo_cartera) FILTER (
                    WHERE {_SQL_ES_MICROCREDITO}
                ), 0) AS saldo_microcredito
            FROM coac_cartera c
            JOIN coac_zonas z ON z.codigo_zona = c.codigo_zona
            WHERE {" AND ".join(condiciones)}
            """
        ),
        params,
    ).one()
    return {
        "creditos": int(fila.creditos or 0),
        "saldo_cartera": float(fila.saldo_cartera or 0),
        "saldo_vencido": float(fila.saldo_vencido or 0),
        "saldo_ndi": float(fila.saldo_ndi or 0),
        "saldo_microcredito": float(fila.saldo_microcredito or 0),
    }


def _agregar_socios(db: Session, seleccion: Seleccion) -> dict:
    filtro_zona, params = predicado_zona(seleccion, incluir_agencia=True, incluir_fecha=False)
    extra_geo, params_geo = _predicado_geo_fila(seleccion, "s")
    extra_fecha, params_fecha = _predicado_fecha_socio(seleccion)
    params = {**params, **params_geo, **params_fecha}
    condiciones = ["TRUE"]
    if filtro_zona:
        condiciones.append(f"({filtro_zona})")
    if extra_geo:
        condiciones.append(f"({extra_geo})")
    if extra_fecha:
        condiciones.append(f"({extra_fecha})")
    fila = db.execute(
        text(
            f"""
            SELECT
                COUNT(*) AS socios,
                COUNT(*) FILTER (
                    WHERE s.genero IS NOT NULL AND btrim(s.genero) <> ''
                ) AS con_genero,
                COUNT(*) FILTER (
                    WHERE s.recibio_capacitacion IS NOT NULL AND btrim(s.recibio_capacitacion) <> ''
                ) AS con_capacitacion,
                COALESCE(SUM(s.saldo_ahorros), 0) AS saldo_ahorros,
                COALESCE(SUM(s.monto_dpf), 0) AS monto_dpf,
                COUNT(*) FILTER (
                    WHERE {_SQL_ES_MUJER}
                      AND s.tiene_credito_vigente = 'S'
                ) AS mujeres_credito,
                COUNT(*) FILTER (
                    WHERE {_SQL_ES_MUJER}
                      AND s.recibio_capacitacion = 'S'
                ) AS mujeres_capacitacion
            FROM coac_socios s
            JOIN coac_zonas z ON z.codigo_zona = s.codigo_zona
            WHERE {" AND ".join(condiciones)}
            """
        ),
        params,
    ).one()
    return {
        "socios": int(fila.socios or 0),
        "con_genero": int(fila.con_genero or 0),
        "con_capacitacion": int(fila.con_capacitacion or 0),
        "saldo_ahorros": float(fila.saldo_ahorros or 0),
        "monto_dpf": float(fila.monto_dpf or 0),
        "mujeres_credito": int(fila.mujeres_credito or 0),
        "mujeres_capacitacion": int(fila.mujeres_capacitacion or 0),
    }


def _agregar_visitas(db: Session, seleccion: Seleccion) -> dict:
    filtro_zona, params = predicado_zona(seleccion, incluir_agencia=False, incluir_fecha=False)
    extra_geo, params_geo = _predicado_geo_fila(seleccion, "v")
    extra_visita, params_visita = _predicado_visita(seleccion)
    params = {**params, **params_geo, **params_visita}
    condiciones = ["TRUE"]
    if filtro_zona:
        condiciones.append(f"({filtro_zona})")
    if extra_geo:
        condiciones.append(f"({extra_geo})")
    if extra_visita:
        condiciones.append(f"({extra_visita})")
    fila = db.execute(
        text(
            f"""
            SELECT
                COUNT(*) AS visitas,
                COUNT(*) FILTER (
                    WHERE lower(btrim(v.resultado)) <> 'no ubicado'
                ) AS cumplidas,
                COUNT(*) FILTER (
                    WHERE {_SQL_ES_CONVERSION}
                ) AS convertidas,
                MAX(v.fecha_visita) AS ultima
            FROM coac_visitas v
            JOIN coac_zonas z ON z.codigo_zona = v.codigo_zona
            WHERE {" AND ".join(condiciones)}
            """
        ),
        params,
    ).one()
    return {
        "visitas": int(fila.visitas or 0),
        "cumplidas": int(fila.cumplidas or 0),
        "convertidas": int(fila.convertidas or 0),
        "ultima": fila.ultima,
    }


def _serie_cartera(db: Session, seleccion: Seleccion, campo: str) -> list[dict]:
    filtro_zona, params_zona = predicado_zona(seleccion, incluir_agencia=False, incluir_fecha=False)
    filtro_cartera, params_cartera = predicado_cartera(seleccion)
    extra_geo, params_geo = _predicado_geo_fila(seleccion, "c")
    params = {**params_zona, **params_cartera, **params_geo}
    condiciones = ["c.fecha_corte IS NOT NULL"]
    if filtro_zona:
        condiciones.append(f"({filtro_zona})")
    if filtro_cartera:
        condiciones.append(f"({filtro_cartera})")
    if extra_geo:
        condiciones.append(f"({extra_geo})")
    filas = db.execute(
        text(
            f"""
            SELECT
                to_char(c.fecha_corte, 'YYYY-MM') AS periodo,
                COUNT(c.id_credito) AS creditos,
                COALESCE(SUM(c.saldo_cartera), 0) AS saldo_cartera,
                COALESCE(SUM(c.saldo_vencido), 0) AS saldo_vencido,
                COALESCE(SUM(c.saldo_ndi), 0) AS saldo_ndi,
                COALESCE(SUM(c.saldo_cartera) FILTER (
                    WHERE {_SQL_ES_MICROCREDITO}
                ), 0) AS saldo_microcredito
            FROM coac_cartera c
            JOIN coac_zonas z ON z.codigo_zona = c.codigo_zona
            WHERE {" AND ".join(condiciones)}
            GROUP BY 1
            ORDER BY 1
            """
        ),
        params,
    ).all()
    salida = []
    for fila in filas:
        periodo = str(fila.periodo)
        if campo == "par_30":
            valor = None
            if int(fila.creditos or 0) > 0:
                valor = par_30(fila.saldo_vencido, fila.saldo_ndi, fila.saldo_cartera)
        elif campo == "microcredito":
            valor = None if int(fila.creditos or 0) <= 0 else round(float(fila.saldo_microcredito or 0), 2)
        else:
            valor = None if int(fila.creditos or 0) <= 0 else round(float(fila.saldo_cartera or 0), 2)
        salida.append(_punto_serie(periodo, valor))
    return salida


def _serie_visitas(db: Session, seleccion: Seleccion, campo: str, hoy: date | None = None) -> list[dict]:
    filtro_zona, params = predicado_zona(seleccion, incluir_agencia=False, incluir_fecha=False)
    extra_geo, params_geo = _predicado_geo_fila(seleccion, "v")
    extra_visita, params_visita = _predicado_visita(seleccion)
    params = {**params, **params_geo, **params_visita}
    condiciones = ["TRUE"]
    if filtro_zona:
        condiciones.append(f"({filtro_zona})")
    if extra_geo:
        condiciones.append(f"({extra_geo})")
    if extra_visita:
        condiciones.append(f"({extra_visita})")
    filas = db.execute(
        text(
            f"""
            SELECT
                to_char(v.fecha_visita, 'YYYY-MM') AS periodo,
                COUNT(*) AS visitas,
                COUNT(*) FILTER (
                    WHERE lower(btrim(v.resultado)) <> 'no ubicado'
                ) AS cumplidas,
                COUNT(*) FILTER (
                    WHERE {_SQL_ES_CONVERSION}
                ) AS convertidas,
                MAX(v.fecha_visita) AS ultima
            FROM coac_visitas v
            JOIN coac_zonas z ON z.codigo_zona = v.codigo_zona
            WHERE {" AND ".join(condiciones)}
            GROUP BY 1
            ORDER BY 1
            """
        ),
        params,
    ).all()
    salida = []
    dia = hoy or date.today()
    for fila in filas:
        periodo = str(fila.periodo)
        total = int(fila.visitas or 0)
        if total <= 0:
            valor = None
        elif campo == "cumplimiento":
            valor = round(100.0 * int(fila.cumplidas or 0) / total, 2)
        elif campo == "conversion":
            valor = round(100.0 * int(fila.convertidas or 0) / total, 2)
        elif fila.ultima is None:
            valor = None
        else:
            valor = (dia - fila.ultima).days
        salida.append(_punto_serie(periodo, valor))
    return salida


def _serie_corte(kpi: dict) -> list[dict]:
    return [
        {
            "periodo": "corte",
            "etiqueta": "Corte actual",
            "valor": kpi["valor"],
            "sin_dato": kpi["sin_dato"],
        }
    ]


def _predicado_geo_fila(seleccion: Seleccion, alias: str) -> tuple[str, dict[str, object]]:
    partes: list[str] = []
    params: dict[str, object] = {}
    if seleccion.provincias:
        partes.append(_disyuncion_normalizada(f"{alias}.provincia", f"{alias}_prov", seleccion.provincias, params))
    if seleccion.cantones:
        partes.append(_disyuncion_normalizada(f"{alias}.canton", f"{alias}_canton", seleccion.cantones, params))
    return " AND ".join(f"({parte})" for parte in partes), params


def _predicado_fecha_socio(seleccion: Seleccion) -> tuple[str, dict[str, object]]:
    if not seleccion.fecha_desde and not seleccion.fecha_hasta:
        return "", {}
    params: dict[str, object] = {}
    cartera = ["c.numero_socio = s.numero_socio"]
    visita = ["v.numero_socio = s.numero_socio"]
    if seleccion.fecha_desde:
        cartera.append("c.fecha_corte >= :fecha_desde_socio")
        visita.append("v.fecha_visita >= :fecha_desde_socio")
        params["fecha_desde_socio"] = seleccion.fecha_desde
    if seleccion.fecha_hasta:
        cartera.append("c.fecha_corte <= :fecha_hasta_socio")
        visita.append("v.fecha_visita <= :fecha_hasta_socio")
        params["fecha_hasta_socio"] = seleccion.fecha_hasta
    sql = (
        "("
        f"EXISTS (SELECT 1 FROM coac_cartera c WHERE {' AND '.join(cartera)})"
        " OR "
        f"EXISTS (SELECT 1 FROM coac_visitas v WHERE {' AND '.join(visita)})"
        ")"
    )
    return sql, params


def _predicado_visita(seleccion: Seleccion) -> tuple[str, dict[str, object]]:
    partes: list[str] = []
    params: dict[str, object] = {}
    if seleccion.agencias:
        partes.append(
            "EXISTS ("
            "SELECT 1 FROM coac_sucursales ag "
            "WHERE ag.csucursal = v.csucursal AND ("
            + _disyuncion_agencia("ag.nombre_agencia", seleccion.agencias, params)
            + ")"
            ")"
        )
    if seleccion.fecha_desde:
        partes.append("v.fecha_visita >= :fecha_desde_visita")
        params["fecha_desde_visita"] = seleccion.fecha_desde
    if seleccion.fecha_hasta:
        partes.append("v.fecha_visita <= :fecha_hasta_visita")
        params["fecha_hasta_visita"] = seleccion.fecha_hasta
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
        clave = f"agencia_visita_{indice}"
        partes.append(f"lower(btrim({columna})) = :{clave}")
        params[clave] = valor.strip().casefold()
    return " OR ".join(partes)


def _punto_serie(periodo: str, valor: float | int | None) -> dict:
    return {
        "periodo": periodo,
        "etiqueta": abreviatura_mes(periodo) if len(periodo) == 7 else periodo,
        "valor": valor,
        "sin_dato": valor is None,
    }


def _con_dato(valor: float | int, unidad: str, formula: str, etiqueta: str) -> dict:
    return {
        "valor": valor,
        "sin_dato": False,
        "etiqueta": etiqueta,
        "unidad": unidad,
        "formula": formula,
        "motivo": None,
    }


def _sin_dato(unidad: str, formula: str, motivo: str) -> dict:
    return {
        "valor": None,
        "sin_dato": True,
        "etiqueta": "Sin dato",
        "unidad": unidad,
        "formula": formula,
        "motivo": motivo,
    }


def _etiqueta_monto(valor: float) -> str:
    return f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


_SQL_ES_MICROCREDITO = "lower(translate(c.tipo_credito, 'ÁÉÍÓÚÜÑáéíóúüñ', 'AEIOUUNAEIOUUN')) LIKE '%microcredito%'"
_SQL_ES_MUJER = "lower(btrim(s.genero)) IN ('f', 'femenino', 'mujer', 'femenina')"
_SQL_ES_CONVERSION = (
    "lower(translate(btrim(v.resultado), 'ÁÉÍÓÚÜÑáéíóúüñ', 'AEIOUUNAEIOUUN')) "
    "IN ('colocacion', 'colocado') OR v.monto_colocado > 0"
)
