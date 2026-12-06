"""Listado paginado y ficha. El nombre y el identificador solo salen en la ficha."""

import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.errores import ErrorAplicacion
from app.modulos.analitica.indice import CONDICION_ACEPTADA

_LIMITE = 50


def registros(
    db: Session,
    *,
    pagina: int,
    limite: int,
    provincia: str,
    canton: str,
    agencia: str,
    texto_libre: str,
    con_coordenadas: bool,
) -> dict:
    pagina = max(1, pagina)
    limite = min(_LIMITE, max(1, limite))
    desplazamiento = (pagina - 1) * limite
    filtros = ["l.estado = 'completado'", CONDICION_ACEPTADA]
    params: dict = {"limite": limite, "desplazamiento": desplazamiento}
    if provincia.strip():
        filtros.append("btrim(u.atributos_socio->>'provincia') = :provincia")
        params["provincia"] = provincia.strip()
    if canton.strip():
        filtros.append("btrim(u.atributos_socio->>'canton') = :canton")
        params["canton"] = canton.strip()
    if agencia.strip():
        filtros.append("lower(btrim(u.atributos_socio->>'agencia')) = lower(:agencia)")
        params["agencia"] = agencia.strip()
    if texto_libre.strip():
        filtros.append(
            "(u.atributos_socio->>'provincia' ILIKE :texto OR "
            "u.atributos_socio->>'canton' ILIKE :texto OR "
            "u.atributos_socio->>'agencia' ILIKE :texto)"
        )
        params["texto"] = f"%{texto_libre.strip()}%"
    donde = " AND ".join(filtros)
    total = db.execute(
        text(
            f"""
            SELECT count(*)
            FROM ubicaciones u
            JOIN lotes_importacion l ON l.id = u.lote_id
            WHERE {donde}
            """
        ),
        params,
    ).scalar()
    filas = db.execute(
        text(
            f"""
            SELECT
                u.id::text AS id,
                ST_X(u.geom) AS longitud,
                ST_Y(u.geom) AS latitud,
                btrim(coalesce(u.atributos_socio->>'provincia', '')) AS provincia,
                btrim(coalesce(u.atributos_socio->>'canton', '')) AS canton,
                btrim(coalesce(u.atributos_socio->>'agencia', '')) AS agencia,
                btrim(coalesce(u.atributos_socio->>'fecha', '')) AS fecha
            FROM ubicaciones u
            JOIN lotes_importacion l ON l.id = u.lote_id
            WHERE {donde}
            ORDER BY u.atributos_socio->>'fecha' DESC, u.id
            LIMIT :limite OFFSET :desplazamiento
            """
        ),
        params,
    ).all()
    items = []
    for fila in filas:
        item = {
            "id": fila.id,
            "provincia": fila.provincia,
            "canton": fila.canton,
            "agencia": fila.agencia,
            "fecha": fila.fecha,
        }
        if con_coordenadas:
            item["longitud"] = float(fila.longitud)
            item["latitud"] = float(fila.latitud)
        items.append(item)
    total_entero = int(total or 0)
    return {
        "pagina": pagina,
        "limite": limite,
        "total": total_entero,
        "paginas": max(1, (total_entero + limite - 1) // limite),
        "con_coordenadas": con_coordenadas,
        "registros": items,
        "nota": "Este listado no incluye nombre ni identificador de la persona.",
    }


def detalle(db: Session, ubicacion_id: uuid.UUID) -> dict:
    fila = db.execute(
        text(
            f"""
            SELECT
                u.id::text AS id,
                ST_X(u.geom) AS longitud,
                ST_Y(u.geom) AS latitud,
                u.atributos_socio AS atributos
            FROM ubicaciones u
            JOIN lotes_importacion l ON l.id = u.lote_id
            WHERE u.id = :id
              AND l.estado = 'completado'
              AND {CONDICION_ACEPTADA}
            """
        ),
        {"id": ubicacion_id},
    ).first()
    if fila is None:
        raise ErrorAplicacion(404, "No hay un registro aceptado con ese identificador.", "registro_inexistente")
    atributos = fila.atributos or {}
    return {
        "id": fila.id,
        "nombre": atributos.get("nombre") or "",
        "identificador_socio": atributos.get("identificador_socio") or "",
        "provincia": atributos.get("provincia") or "",
        "canton": atributos.get("canton") or "",
        "agencia": atributos.get("agencia") or "",
        "fecha": atributos.get("fecha") or "",
        "longitud": float(fila.longitud),
        "latitud": float(fila.latitud),
        "nota": "El nombre y el identificador solo se muestran en esta ficha.",
    }
