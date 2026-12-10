"""Ficha de potencial socio, listado reciente y baja."""

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.dependencias import exige, obtener_db
from app.errores import ErrorAplicacion
from app.modelos import Usuario
from app.modulos.socios import servicio

router = APIRouter(prefix="/api/socios", tags=["socios"])


class FichaEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")
    identificador: str | None = None
    nombre: str | None = None
    actividad_economica: str | None = None
    provincia: str | None = None
    canton: str | None = None
    barrio: str | None = None
    cedula: str | None = None
    correo: str | None = None
    latitud: float | None = None
    longitud: float | None = None


@router.get("/catalogo")
def catalogo(
    _: Usuario = Depends(exige("sesion.cerrar")),
    db: Session = Depends(obtener_db),
) -> dict:
    return servicio.catalogo(db)


@router.get("/provincia")
def provincia_en_punto(
    latitud: float,
    longitud: float,
    _: Usuario = Depends(exige("sesion.cerrar")),
    db: Session = Depends(obtener_db),
) -> dict:
    if not -90 <= latitud <= 90 or not -180 <= longitud <= 180:
        raise ErrorAplicacion(422, "La coordenada está fuera de rango.", "coordenada_invalida")
    return servicio.provincia_en(db, latitud, longitud)


@router.get("/recientes")
def recientes(
    texto: str = "",
    _: Usuario = Depends(exige("registros.crear")),
    db: Session = Depends(obtener_db),
) -> dict:
    return servicio.recientes(db, texto)


@router.post("", status_code=201)
def guardar(
    entrada: FichaEntrada,
    actor: Usuario = Depends(exige("registros.crear")),
    db: Session = Depends(obtener_db),
) -> dict:
    return servicio.guardar(db, actor, entrada.model_dump())


@router.delete("/{ubicacion_id}", status_code=204)
def eliminar(
    ubicacion_id: uuid.UUID,
    actor: Usuario = Depends(exige("registros.crear")),
    db: Session = Depends(obtener_db),
) -> None:
    servicio.eliminar(db, actor, ubicacion_id)
