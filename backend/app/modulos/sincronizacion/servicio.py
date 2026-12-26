"""Sincroniza las vistas de COAC_CORE hacia PostGIS de forma idempotente."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, date, datetime

from sqlalchemy import bindparam, select, text
from sqlalchemy.orm import Session

from app.errores import ErrorAplicacion
from app.modelos import InformeValidacion, LoteImportacion, LoteSincronizacion, Usuario
from app.modulos.analitica.indice import recalcular
from app.modulos.auditoria.servicio import registrar
from app.modulos.cobertura.datos import normalizar
from app.modulos.importaciones.contrato import VERSION_CONTRATO
from app.modulos.sincronizacion.conector import (
    MENSAJE_NO_CONFIGURADO,
    ErrorOracle,
    InstantaneaCoac,
    obtener_lector,
    oracle_configurado,
)

COMPLETADO = "completado"
FALLIDO = "fallido"
EJECUTANDOSE = "ejecutandose"
FORMATO_ORACLE = "oracle"
NOMBRE_LOTE = "Oracle COAC_CORE"
ETIQUETAS = {
    EJECUTANDOSE: "Ejecutándose",
    COMPLETADO: "Completado",
    FALLIDO: "Fallido",
}


def estado(db: Session) -> dict:
    ultimo = db.scalar(select(LoteSincronizacion).order_by(LoteSincronizacion.fecha.desc()).limit(1))
    configurado = oracle_configurado()
    return {
        "configurado": configurado,
        "mensaje": (
            "Oracle está configurado. La sincronización lee solo las cuatro vistas de COAC_CORE."
            if configurado
            else MENSAJE_NO_CONFIGURADO
        ),
        "ultimo": _publico(db, ultimo) if ultimo else None,
        "historial": [_publico(db, lote) for lote in _historial(db)],
    }


def detalle(db: Session, lote_id: uuid.UUID) -> dict:
    lote = db.get(LoteSincronizacion, lote_id)
    if lote is None:
        raise ErrorAplicacion(404, "El lote de sincronización no existe.", "lote_sincronizacion_desconocido")
    return _publico(db, lote)


def sincronizar(db: Session, actor: Usuario) -> dict:
    ahora = datetime.now(UTC)
    lote = LoteSincronizacion(
        actor_id=actor.id,
        fecha=ahora,
        actualizado_en=ahora,
        estado=EJECUTANDOSE,
        conteos={},
        mensaje="Sincronización en curso.",
    )
    db.add(lote)
    db.flush()
    try:
        instantanea = obtener_lector().leer()
        conteos = _aplicar(db, lote, instantanea, ahora)
        lote_importacion = _registrar_lote_fuente(db, actor, lote, conteos, ahora)
        lote.lote_importacion_id = lote_importacion.id
        lote.estado = COMPLETADO
        lote.conteos = conteos
        lote.mensaje = "La sincronización desde Oracle terminó correctamente."
        lote.actualizado_en = datetime.now(UTC)
        db.flush()
        recalcular(db, actor.id)
        _auditar(
            db,
            actor,
            lote,
            "exito",
            despues={"estado": COMPLETADO, "conteos": conteos, "lote_fuente": str(lote_importacion.id)},
            mensaje="Se sincronizaron las vistas de COAC_CORE hacia PostGIS.",
        )
        db.commit()
    except ErrorOracle as exc:
        db.rollback()
        _cerrar_fallo(db, actor, lote.id, ahora, exc.detalle, exc.codigo)
        raise
    except ErrorAplicacion:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        _cerrar_fallo(
            db,
            actor,
            lote.id,
            ahora,
            "La sincronización se abortó y no quedó un corte a medias.",
            "sincronizacion_abortada",
        )
        raise ErrorAplicacion(
            409,
            "La sincronización se abortó. No quedó un corte a medias.",
            "sincronizacion_abortada",
        ) from None
    return detalle(db, lote.id)


def _aplicar(db: Session, lote: LoteSincronizacion, instantanea: InstantaneaCoac, ahora: datetime) -> dict:
    zonas = _zonas_de(instantanea)
    sucursales = instantanea.sucursales
    socios = instantanea.socios
    cartera = instantanea.cartera
    visitas = instantanea.visitas
    _exigir_claves(socios, "numero_socio", "socio")
    _exigir_claves(sucursales, "csucursal", "sucursal")
    _exigir_claves(cartera, "id_credito", "crédito")
    _exigir_claves(visitas, "id_visita", "visita")

    previos = {
        "zonas": _existentes(db, "coac_zonas", "codigo_zona"),
        "sucursales": _existentes(db, "coac_sucursales", "csucursal"),
        "socios": _existentes(db, "coac_socios", "numero_socio"),
        "cartera": _existentes(db, "coac_cartera", "id_credito"),
        "visitas": _existentes(db, "coac_visitas", "id_visita"),
    }

    for zona in zonas:
        _upsert_zona(db, zona, lote.id, ahora)
    db.flush()
    for sucursal in sucursales:
        _upsert_sucursal(db, sucursal, lote.id, ahora)
    db.flush()

    agencia_por_zona = _agencia_por_zona(sucursales)
    fecha_por_socio = _fecha_por_socio(cartera, visitas)
    insertados = 0
    actualizados = 0
    for socio in socios:
        numero = str(socio["numero_socio"])
        if numero in previos["socios"]:
            actualizados += 1
        else:
            insertados += 1
        ubicacion_id = _upsert_ubicacion(db, socio, agencia_por_zona, fecha_por_socio)
        _upsert_socio(db, socio, ubicacion_id, lote.id, ahora)
    db.flush()

    for credito in cartera:
        _upsert_cartera(db, credito, lote.id, ahora)
    for visita in visitas:
        _upsert_visita(db, visita, lote.id, ahora)
    db.flush()

    _retirar_ausentes(db, "coac_cartera", "id_credito", {str(item["id_credito"]) for item in cartera})
    _retirar_ausentes(db, "coac_visitas", "id_visita", {str(item["id_visita"]) for item in visitas})

    return {
        "socios_leidos": len(socios),
        "socios_insertados": insertados,
        "socios_actualizados": actualizados,
        "sucursales": len(sucursales),
        "zonas": len(zonas),
        "cartera": len(cartera),
        "visitas": len(visitas),
        "sincronizados": insertados,
        "actualizados": actualizados,
    }


def _registrar_lote_fuente(
    db: Session,
    actor: Usuario,
    lote: LoteSincronizacion,
    conteos: dict,
    ahora: datetime,
) -> LoteImportacion:
    previos = db.scalars(
        select(LoteImportacion).where(
            LoteImportacion.formato == FORMATO_ORACLE,
            LoteImportacion.estado == "completado",
        )
    ).all()
    for previo in previos:
        previo.estado = "retirado"
        previo.actualizado_en = ahora
    resumen = hashlib.sha256(f"{lote.id}:{ahora.isoformat()}".encode()).hexdigest()
    fuente = LoteImportacion(
        nombre_archivo=NOMBRE_LOTE,
        formato=FORMATO_ORACLE,
        estado="completado",
        fecha=ahora,
        actualizado_en=ahora,
        actor_id=actor.id,
        resumen_criptografico=resumen,
        contrato_version=VERSION_CONTRATO,
    )
    db.add(fuente)
    db.flush()
    db.add(
        InformeValidacion(
            lote_id=fuente.id,
            total_procesadas=int(conteos["socios_leidos"]),
            total_aceptadas=int(conteos["socios_leidos"]),
            total_observadas=0,
            observaciones={
                "estructura_valida": True,
                "origen": "oracle",
                "conteos": conteos,
                "lote_sincronizacion": str(lote.id),
            },
        )
    )
    db.execute(
        text(
            """
            UPDATE ubicaciones
            SET lote_id = :lote
            WHERE atributos_socio->>'origen' = 'oracle'
            """
        ),
        {"lote": fuente.id},
    )
    db.flush()
    return fuente


def _upsert_ubicacion(
    db: Session,
    socio: dict,
    agencia_por_zona: dict[str, str],
    fecha_por_socio: dict[str, str],
) -> uuid.UUID:
    numero = str(socio["numero_socio"])
    clave = normalizar(numero)
    existente = db.execute(
        text(
            """
            SELECT id
            FROM ubicaciones
            WHERE atributos_socio->>'origen' = 'oracle'
              AND atributos_socio->>'identificador_clave' = :clave
            LIMIT 1
            """
        ),
        {"clave": clave},
    ).scalar()
    provincia = str(socio.get("provincia") or "")
    canton = str(socio.get("canton") or "")
    parroquia = str(socio.get("parroquia") or "")
    zona = str(socio.get("codigo_zona") or "")
    atributos = {
        "identificador_socio": numero,
        "identificador_clave": clave,
        "nombre": numero,
        "provincia": provincia,
        "provincia_clave": normalizar(provincia) if provincia else None,
        "canton": canton,
        "canton_clave": normalizar(canton) if canton else None,
        "parroquia": parroquia,
        "codigo_zona": zona,
        "agencia": agencia_por_zona.get(zona, ""),
        "fecha": fecha_por_socio.get(numero, ""),
        "clasificacion": "aceptada",
        "motivos": [],
        "origen": "oracle",
        "saldo_ahorros": socio.get("saldo_ahorros") or 0,
        "monto_dpf": socio.get("monto_dpf") or 0,
        "tiene_ahorro_activo": socio.get("tiene_ahorro_activo"),
        "tiene_dpf_activo": socio.get("tiene_dpf_activo"),
        "tiene_credito_vigente": socio.get("tiene_credito_vigente"),
    }
    latitud = float(socio["latitud"])
    longitud = float(socio["longitud"])
    if existente:
        db.execute(
            text(
                """
                UPDATE ubicaciones
                SET geom = ST_SetSRID(ST_MakePoint(:lon, :lat), 4326),
                    atributos_socio = CAST(:attrs AS jsonb)
                WHERE id = :id
                """
            ),
            {"id": existente, "lon": longitud, "lat": latitud, "attrs": json.dumps(atributos)},
        )
        return existente
    nuevo = db.execute(
        text(
            """
            INSERT INTO ubicaciones (id, geom, creado_en, lote_id, atributos_socio)
            VALUES (
                gen_random_uuid(),
                ST_SetSRID(ST_MakePoint(:lon, :lat), 4326),
                now(),
                NULL,
                CAST(:attrs AS jsonb)
            )
            RETURNING id
            """
        ),
        {"lon": longitud, "lat": latitud, "attrs": json.dumps(atributos)},
    ).scalar_one()
    return nuevo


def _upsert_zona(db: Session, zona: dict, lote_id: uuid.UUID, ahora: datetime) -> None:
    db.execute(
        text(
            """
            INSERT INTO coac_zonas (
                codigo_zona, provincia, canton, parroquia, poblacion_inec, hogares_negocios_inec,
                latitud_centroide, longitud_centroide, sincronizado_en, lote_id
            ) VALUES (
                :codigo_zona, :provincia, :canton, :parroquia, :poblacion_inec, :hogares_negocios_inec,
                :latitud_centroide, :longitud_centroide, :ahora, :lote_id
            )
            ON CONFLICT (codigo_zona) DO UPDATE SET
                provincia = EXCLUDED.provincia,
                canton = EXCLUDED.canton,
                parroquia = EXCLUDED.parroquia,
                poblacion_inec = EXCLUDED.poblacion_inec,
                hogares_negocios_inec = EXCLUDED.hogares_negocios_inec,
                latitud_centroide = EXCLUDED.latitud_centroide,
                longitud_centroide = EXCLUDED.longitud_centroide,
                sincronizado_en = EXCLUDED.sincronizado_en,
                lote_id = EXCLUDED.lote_id
            """
        ),
        {
            "codigo_zona": str(zona["codigo_zona"]),
            "provincia": str(zona.get("provincia") or ""),
            "canton": str(zona.get("canton") or ""),
            "parroquia": str(zona.get("parroquia") or ""),
            "poblacion_inec": int(zona.get("poblacion_inec") or 0),
            "hogares_negocios_inec": int(zona.get("hogares_negocios_inec") or 0),
            "latitud_centroide": zona.get("latitud_centroide"),
            "longitud_centroide": zona.get("longitud_centroide"),
            "ahora": ahora,
            "lote_id": lote_id,
        },
    )


def _upsert_sucursal(db: Session, sucursal: dict, lote_id: uuid.UUID, ahora: datetime) -> None:
    db.execute(
        text(
            """
            INSERT INTO coac_sucursales (
                csucursal, nombre_agencia, codigo_zona, provincia, canton, parroquia,
                latitud, longitud, poblacion_inec, hogares_negocios_inec, geom, sincronizado_en, lote_id
            ) VALUES (
                :csucursal, :nombre_agencia, :codigo_zona, :provincia, :canton, :parroquia,
                :latitud, :longitud, :poblacion_inec, :hogares_negocios_inec,
                ST_SetSRID(ST_MakePoint(:longitud, :latitud), 4326), :ahora, :lote_id
            )
            ON CONFLICT (csucursal) DO UPDATE SET
                nombre_agencia = EXCLUDED.nombre_agencia,
                codigo_zona = EXCLUDED.codigo_zona,
                provincia = EXCLUDED.provincia,
                canton = EXCLUDED.canton,
                parroquia = EXCLUDED.parroquia,
                latitud = EXCLUDED.latitud,
                longitud = EXCLUDED.longitud,
                poblacion_inec = EXCLUDED.poblacion_inec,
                hogares_negocios_inec = EXCLUDED.hogares_negocios_inec,
                geom = EXCLUDED.geom,
                sincronizado_en = EXCLUDED.sincronizado_en,
                lote_id = EXCLUDED.lote_id
            """
        ),
        {
            "csucursal": str(sucursal["csucursal"]),
            "nombre_agencia": str(sucursal.get("nombre_agencia") or sucursal["csucursal"]),
            "codigo_zona": str(sucursal["codigo_zona"]),
            "provincia": str(sucursal.get("provincia") or ""),
            "canton": str(sucursal.get("canton") or ""),
            "parroquia": str(sucursal.get("parroquia") or ""),
            "latitud": float(sucursal["latitud"]),
            "longitud": float(sucursal["longitud"]),
            "poblacion_inec": sucursal.get("poblacion_inec"),
            "hogares_negocios_inec": sucursal.get("hogares_negocios_inec"),
            "ahora": ahora,
            "lote_id": lote_id,
        },
    )


def _upsert_socio(db: Session, socio: dict, ubicacion_id: uuid.UUID, lote_id: uuid.UUID, ahora: datetime) -> None:
    db.execute(
        text(
            """
            INSERT INTO coac_socios (
                numero_socio, codigo_zona, provincia, canton, parroquia, latitud, longitud,
                genero, fecha_nacimiento, etnia, nivel_instruccion, cabeza_hogar, recibio_capacitacion,
                saldo_ahorros, monto_dpf, tiene_ahorro_activo, tiene_dpf_activo, tiene_credito_vigente,
                geom, ubicacion_id, sincronizado_en, lote_id
            ) VALUES (
                :numero_socio, :codigo_zona, :provincia, :canton, :parroquia, :latitud, :longitud,
                :genero, :fecha_nacimiento, :etnia, :nivel_instruccion, :cabeza_hogar, :recibio_capacitacion,
                :saldo_ahorros, :monto_dpf, :tiene_ahorro_activo, :tiene_dpf_activo, :tiene_credito_vigente,
                ST_SetSRID(ST_MakePoint(:longitud, :latitud), 4326), :ubicacion_id, :ahora, :lote_id
            )
            ON CONFLICT (numero_socio) DO UPDATE SET
                codigo_zona = EXCLUDED.codigo_zona,
                provincia = EXCLUDED.provincia,
                canton = EXCLUDED.canton,
                parroquia = EXCLUDED.parroquia,
                latitud = EXCLUDED.latitud,
                longitud = EXCLUDED.longitud,
                genero = EXCLUDED.genero,
                fecha_nacimiento = EXCLUDED.fecha_nacimiento,
                etnia = EXCLUDED.etnia,
                nivel_instruccion = EXCLUDED.nivel_instruccion,
                cabeza_hogar = EXCLUDED.cabeza_hogar,
                recibio_capacitacion = EXCLUDED.recibio_capacitacion,
                saldo_ahorros = EXCLUDED.saldo_ahorros,
                monto_dpf = EXCLUDED.monto_dpf,
                tiene_ahorro_activo = EXCLUDED.tiene_ahorro_activo,
                tiene_dpf_activo = EXCLUDED.tiene_dpf_activo,
                tiene_credito_vigente = EXCLUDED.tiene_credito_vigente,
                geom = EXCLUDED.geom,
                ubicacion_id = EXCLUDED.ubicacion_id,
                sincronizado_en = EXCLUDED.sincronizado_en,
                lote_id = EXCLUDED.lote_id
            """
        ),
        {
            "numero_socio": str(socio["numero_socio"]),
            "codigo_zona": str(socio["codigo_zona"]),
            "provincia": str(socio.get("provincia") or ""),
            "canton": str(socio.get("canton") or ""),
            "parroquia": str(socio.get("parroquia") or ""),
            "latitud": float(socio["latitud"]),
            "longitud": float(socio["longitud"]),
            "genero": socio.get("genero"),
            "fecha_nacimiento": _fecha(socio.get("fecha_nacimiento")),
            "etnia": socio.get("etnia"),
            "nivel_instruccion": socio.get("nivel_instruccion"),
            "cabeza_hogar": socio.get("cabeza_hogar"),
            "recibio_capacitacion": socio.get("recibio_capacitacion"),
            "saldo_ahorros": socio.get("saldo_ahorros") or 0,
            "monto_dpf": socio.get("monto_dpf") or 0,
            "tiene_ahorro_activo": socio.get("tiene_ahorro_activo") or "N",
            "tiene_dpf_activo": socio.get("tiene_dpf_activo") or "N",
            "tiene_credito_vigente": socio.get("tiene_credito_vigente") or "N",
            "ubicacion_id": ubicacion_id,
            "ahora": ahora,
            "lote_id": lote_id,
        },
    )


def _upsert_cartera(db: Session, credito: dict, lote_id: uuid.UUID, ahora: datetime) -> None:
    db.execute(
        text(
            """
            INSERT INTO coac_cartera (
                id_credito, numero_socio, csucursal, codigo_zona, provincia, canton, parroquia,
                latitud, longitud, tipo_credito, saldo_cartera, saldo_vencido, saldo_ndi, dias_mora,
                provision, estado_credito, fecha_corte, sincronizado_en, lote_id
            ) VALUES (
                :id_credito, :numero_socio, :csucursal, :codigo_zona, :provincia, :canton, :parroquia,
                :latitud, :longitud, :tipo_credito, :saldo_cartera, :saldo_vencido, :saldo_ndi, :dias_mora,
                :provision, :estado_credito, :fecha_corte, :ahora, :lote_id
            )
            ON CONFLICT (id_credito) DO UPDATE SET
                numero_socio = EXCLUDED.numero_socio,
                csucursal = EXCLUDED.csucursal,
                codigo_zona = EXCLUDED.codigo_zona,
                provincia = EXCLUDED.provincia,
                canton = EXCLUDED.canton,
                parroquia = EXCLUDED.parroquia,
                latitud = EXCLUDED.latitud,
                longitud = EXCLUDED.longitud,
                tipo_credito = EXCLUDED.tipo_credito,
                saldo_cartera = EXCLUDED.saldo_cartera,
                saldo_vencido = EXCLUDED.saldo_vencido,
                saldo_ndi = EXCLUDED.saldo_ndi,
                dias_mora = EXCLUDED.dias_mora,
                provision = EXCLUDED.provision,
                estado_credito = EXCLUDED.estado_credito,
                fecha_corte = EXCLUDED.fecha_corte,
                sincronizado_en = EXCLUDED.sincronizado_en,
                lote_id = EXCLUDED.lote_id
            """
        ),
        {
            "id_credito": str(credito["id_credito"]),
            "numero_socio": str(credito["numero_socio"]),
            "csucursal": str(credito.get("csucursal") or ""),
            "codigo_zona": str(credito.get("codigo_zona") or ""),
            "provincia": str(credito.get("provincia") or ""),
            "canton": str(credito.get("canton") or ""),
            "parroquia": str(credito.get("parroquia") or ""),
            "latitud": credito.get("latitud"),
            "longitud": credito.get("longitud"),
            "tipo_credito": str(credito.get("tipo_credito") or ""),
            "saldo_cartera": credito.get("saldo_cartera") or 0,
            "saldo_vencido": credito.get("saldo_vencido") or 0,
            "saldo_ndi": credito.get("saldo_ndi") or 0,
            "dias_mora": int(credito.get("dias_mora") or 0),
            "provision": credito.get("provision") or 0,
            "estado_credito": str(credito.get("estado_credito") or ""),
            "fecha_corte": _fecha(credito.get("fecha_corte")),
            "ahora": ahora,
            "lote_id": lote_id,
        },
    )


def _upsert_visita(db: Session, visita: dict, lote_id: uuid.UUID, ahora: datetime) -> None:
    db.execute(
        text(
            """
            INSERT INTO coac_visitas (
                id_visita, numero_socio, csucursal, codigo_zona, provincia, canton, parroquia,
                latitud, longitud, codigo_oficial, fecha_visita, resultado, monto_colocado,
                sincronizado_en, lote_id
            ) VALUES (
                :id_visita, :numero_socio, :csucursal, :codigo_zona, :provincia, :canton, :parroquia,
                :latitud, :longitud, :codigo_oficial, :fecha_visita, :resultado, :monto_colocado,
                :ahora, :lote_id
            )
            ON CONFLICT (id_visita) DO UPDATE SET
                numero_socio = EXCLUDED.numero_socio,
                csucursal = EXCLUDED.csucursal,
                codigo_zona = EXCLUDED.codigo_zona,
                provincia = EXCLUDED.provincia,
                canton = EXCLUDED.canton,
                parroquia = EXCLUDED.parroquia,
                latitud = EXCLUDED.latitud,
                longitud = EXCLUDED.longitud,
                codigo_oficial = EXCLUDED.codigo_oficial,
                fecha_visita = EXCLUDED.fecha_visita,
                resultado = EXCLUDED.resultado,
                monto_colocado = EXCLUDED.monto_colocado,
                sincronizado_en = EXCLUDED.sincronizado_en,
                lote_id = EXCLUDED.lote_id
            """
        ),
        {
            "id_visita": str(visita["id_visita"]),
            "numero_socio": str(visita["numero_socio"]),
            "csucursal": str(visita.get("csucursal") or ""),
            "codigo_zona": str(visita.get("codigo_zona") or ""),
            "provincia": str(visita.get("provincia") or ""),
            "canton": str(visita.get("canton") or ""),
            "parroquia": str(visita.get("parroquia") or ""),
            "latitud": visita.get("latitud"),
            "longitud": visita.get("longitud"),
            "codigo_oficial": str(visita.get("codigo_oficial") or ""),
            "fecha_visita": _fecha(visita.get("fecha_visita")),
            "resultado": str(visita.get("resultado") or ""),
            "monto_colocado": visita.get("monto_colocado") or 0,
            "ahora": ahora,
            "lote_id": lote_id,
        },
    )


def _zonas_de(instantanea: InstantaneaCoac) -> list[dict]:
    zonas: dict[str, dict] = {}
    for fila in (*instantanea.socios, *instantanea.sucursales, *instantanea.cartera, *instantanea.visitas):
        codigo = str(fila.get("codigo_zona") or "").strip()
        if not codigo or codigo in zonas:
            if codigo and codigo in zonas:
                actual = zonas[codigo]
                if actual.get("latitud_centroide") is None and fila.get("latitud_centroide") is not None:
                    actual["latitud_centroide"] = fila.get("latitud_centroide")
                    actual["longitud_centroide"] = fila.get("longitud_centroide")
            continue
        zonas[codigo] = {
            "codigo_zona": codigo,
            "provincia": fila.get("provincia") or "",
            "canton": fila.get("canton") or "",
            "parroquia": fila.get("parroquia") or "",
            "poblacion_inec": fila.get("poblacion_inec") or 0,
            "hogares_negocios_inec": fila.get("hogares_negocios_inec") or 0,
            "latitud_centroide": fila.get("latitud_centroide"),
            "longitud_centroide": fila.get("longitud_centroide"),
        }
    return list(zonas.values())


def _agencia_por_zona(sucursales: list[dict]) -> dict[str, str]:
    mapa: dict[str, str] = {}
    for sucursal in sucursales:
        zona = str(sucursal.get("codigo_zona") or "")
        if zona and zona not in mapa:
            mapa[zona] = str(sucursal.get("nombre_agencia") or sucursal.get("csucursal") or "")
    return mapa


def _fecha_por_socio(cartera: list[dict], visitas: list[dict]) -> dict[str, str]:
    fechas: dict[str, str] = {}
    for fila in (*cartera, *visitas):
        numero = str(fila.get("numero_socio") or "")
        valor = _fecha_texto(fila.get("fecha_corte") or fila.get("fecha_visita"))
        if not numero or not valor:
            continue
        previo = fechas.get(numero)
        if previo is None or valor > previo:
            fechas[numero] = valor
    return fechas


def _exigir_claves(filas: list[dict], campo: str, etiqueta: str) -> None:
    vistos: set[str] = set()
    for fila in filas:
        clave = str(fila.get(campo) or "").strip()
        if not clave:
            raise ErrorAplicacion(422, f"Una fila de {etiqueta} no trae {campo}.", "oracle_fila_incompleta")
        if clave in vistos:
            raise ErrorAplicacion(422, f"Oracle devolvió un {etiqueta} repetido ({clave}).", "oracle_clave_duplicada")
        vistos.add(clave)


def _existentes(db: Session, tabla: str, columna: str) -> set[str]:
    filas = db.execute(text(f"SELECT {columna} FROM {tabla}")).all()
    return {str(fila[0]) for fila in filas}


def _retirar_ausentes(db: Session, tabla: str, columna: str, vigentes: set[str]) -> None:
    actuales = _existentes(db, tabla, columna)
    sobrantes = actuales - vigentes
    if not sobrantes:
        return
    db.execute(
        text(f"DELETE FROM {tabla} WHERE {columna} IN :claves").bindparams(bindparam("claves", expanding=True)),
        {"claves": list(sobrantes)},
    )


def _historial(db: Session) -> list[LoteSincronizacion]:
    return list(db.scalars(select(LoteSincronizacion).order_by(LoteSincronizacion.fecha.desc()).limit(20)).all())


def _publico(db: Session, lote: LoteSincronizacion) -> dict:
    actor = db.scalar(select(Usuario.identificador).where(Usuario.id == lote.actor_id))
    conteos = dict(lote.conteos or {})
    return {
        "id": str(lote.id),
        "lote_fuente_id": None if lote.lote_importacion_id is None else str(lote.lote_importacion_id),
        "actor": actor,
        "fecha": lote.fecha.astimezone(UTC).isoformat(),
        "actualizado_en": lote.actualizado_en.astimezone(UTC).isoformat(),
        "estado": ETIQUETAS.get(lote.estado, lote.estado),
        "estado_codigo": lote.estado,
        "conteos": conteos,
        "mensaje": lote.mensaje,
        "sincronizados": int(conteos.get("sincronizados") or 0),
        "actualizados": int(conteos.get("actualizados") or 0),
    }


def _cerrar_fallo(
    db: Session,
    actor: Usuario,
    lote_id: uuid.UUID,
    ahora: datetime,
    mensaje: str,
    codigo: str,
) -> None:
    lote = LoteSincronizacion(
        id=lote_id,
        actor_id=actor.id,
        fecha=ahora,
        actualizado_en=datetime.now(UTC),
        estado=FALLIDO,
        conteos={},
        mensaje=mensaje[:400],
    )
    db.merge(lote)
    _auditar(
        db,
        actor,
        lote,
        "fallo",
        codigo_error=codigo,
        despues={"estado": FALLIDO},
        mensaje=mensaje[:400],
    )
    db.commit()


def _auditar(
    db: Session,
    actor: Usuario,
    lote: LoteSincronizacion,
    resultado: str,
    *,
    codigo_error: str | None = None,
    despues: dict | None = None,
    mensaje: str | None = None,
) -> None:
    registrar(
        db,
        actor_tipo="usuario",
        actor_id=actor.id,
        actor_etiqueta=actor.identificador,
        operacion="sincronizacion.oracle",
        entidad_tipo="lote",
        entidad_id=str(lote.id),
        resultado=resultado,
        codigo_error=codigo_error,
        despues=despues,
        mensaje=mensaje,
    )


def _fecha(valor: object) -> date | None:
    texto = _fecha_texto(valor)
    if not texto:
        return None
    return date.fromisoformat(texto)


def _fecha_texto(valor: object) -> str:
    if valor is None or valor == "":
        return ""
    if isinstance(valor, datetime):
        return valor.date().isoformat()
    if isinstance(valor, date):
        return valor.isoformat()
    texto = str(valor)
    return texto[:10] if len(texto) >= 10 else texto
