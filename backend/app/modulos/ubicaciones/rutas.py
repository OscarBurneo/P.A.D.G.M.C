"""Consulta agregada, listado y alta manual. El nombre solo sale en la ficha."""

import uuid
from typing import Any

from fastapi import APIRouter, Body, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.dependencias import exige, obtener_db
from app.modelos import Usuario
from app.modulos.analitica.indice import CONDICION_ACEPTADA
from app.modulos.auth.servicio import permisos_de
from app.modulos.ubicaciones.consulta import detalle as ficha
from app.modulos.ubicaciones.consulta import registros as listar_registros
from app.modulos.ubicaciones.servicio import registrar as registrar_ubicacion

router = APIRouter(prefix="/api/ubicaciones", tags=["ubicaciones"])


@router.get("")
def consultar(
    _: Usuario = Depends(exige("ubicaciones.consultar")),
    db: Session = Depends(obtener_db),
) -> dict:
    total = db.execute(
        text(
            f"""
            SELECT count(*)
            FROM ubicaciones u
            LEFT JOIN lotes_importacion l ON l.id = u.lote_id
            WHERE (l.estado = 'completado' OR u.lote_id IS NULL)
              AND {CONDICION_ACEPTADA}
            """
        )
    ).scalar()
    return {
        "total_registros": int(total or 0),
        "agregado": [],
        "nota": (
            "Conteo de registros aceptados, incluidos los de alta manual. Esta respuesta no identifica a cada socio."
        ),
    }


@router.get("/registros")
def registros(
    pagina: int = 1,
    limite: int = 20,
    provincia: str = "",
    canton: str = "",
    agencia: str = "",
    texto: str = "",
    actor: Usuario = Depends(exige("ubicaciones.consultar")),
    db: Session = Depends(obtener_db),
) -> dict:
    return listar_registros(
        db,
        pagina=pagina,
        limite=limite,
        provincia=provincia,
        canton=canton,
        agencia=agencia,
        texto_libre=texto,
        con_coordenadas="mapas.ver_puntos" in permisos_de(actor),
    )


@router.get("/{ubicacion_id}/detalle")
def detalle_registro(
    ubicacion_id: uuid.UUID,
    _: Usuario = Depends(exige("mapas.detalle")),
    db: Session = Depends(obtener_db),
) -> dict:
    return ficha(db, ubicacion_id)


@router.post("", status_code=201)
def registrar(
    datos: Any = Body(...),
    actor: Usuario = Depends(exige("importaciones.publicar")),
    db: Session = Depends(obtener_db),
) -> dict:
    return registrar_ubicacion(db, actor, datos)
