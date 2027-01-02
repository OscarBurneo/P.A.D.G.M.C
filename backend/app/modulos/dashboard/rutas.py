"""Lectura agregada del inicio. Usa los mismos filtros que el mapa."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from starlette.datastructures import QueryParams

from app.dependencias import exige, obtener_db
from app.errores import ErrorAplicacion
from app.modelos import Usuario
from app.modulos.dashboard.indicadores import indicadores
from app.modulos.dashboard.servicio import resumen
from app.modulos.mapas.capas import capa_indicador
from app.modulos.mapas.consulta import calor
from app.modulos.mapas.filtros import interpretar

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/resumen")
def resumen_dashboard(
    request: Request,
    _: Usuario = Depends(exige("mapas.ver")),
    db: Session = Depends(obtener_db),
) -> dict:
    return resumen(db, interpretar(request.query_params, db))


@router.get("/indicadores")
def indicadores_dashboard(
    request: Request,
    _: Usuario = Depends(exige("mapas.ver")),
    db: Session = Depends(obtener_db),
) -> dict:
    return indicadores(db, interpretar(request.query_params, db))


@router.get("/mapa")
def mapa_dashboard(
    request: Request,
    indicador: str = "total",
    _: Usuario = Depends(exige("mapas.ver")),
    db: Session = Depends(obtener_db),
) -> dict:
    codigo = indicador.strip().casefold()
    if codigo not in {"total", "mora", "acceso"}:
        raise ErrorAplicacion(422, "El indicador del mapa no está definido.", "indicador_desconocido")
    pares = [(clave, valor) for clave, valor in request.query_params.multi_items() if clave != "indicador"]
    consulta = QueryParams(pares)
    seleccion = interpretar(consulta, db)
    if codigo == "total":
        base = calor(db, seleccion)
        return {**base, "indicador": "total", "sintetico": False, "regla": "registros aceptados"}
    return capa_indicador(db, seleccion, codigo)
