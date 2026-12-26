"""Consulta y disparo de la sincronización Oracle → PostGIS."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencias import exige, obtener_db
from app.modelos import Usuario
from app.modulos.sincronizacion import servicio

router = APIRouter(prefix="/api/sincronizacion", tags=["sincronizacion"])


@router.get("/oracle")
def consultar(
    _: Usuario = Depends(exige("importaciones.cargar")),
    db: Session = Depends(obtener_db),
) -> dict:
    return servicio.estado(db)


@router.post("/oracle")
def sincronizar(
    usuario: Usuario = Depends(exige("importaciones.cargar")),
    db: Session = Depends(obtener_db),
) -> dict:
    return servicio.sincronizar(db, usuario)


@router.get("/oracle/{lote_id}")
def consultar_lote(
    lote_id: uuid.UUID,
    _: Usuario = Depends(exige("importaciones.cargar")),
    db: Session = Depends(obtener_db),
) -> dict:
    return servicio.detalle(db, lote_id)
