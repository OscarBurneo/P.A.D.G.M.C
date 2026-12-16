"""Consulta y cambio de roles y permisos."""

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.dependencias import exige_administrador, obtener_db
from app.modelos import Usuario
from app.modulos.autorizacion import servicio

router = APIRouter(tags=["autorización"])


class CambioRol(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    rol_codigo: str = Field(min_length=2, max_length=40)


class CambioPermisos(BaseModel):
    model_config = ConfigDict(extra="forbid")
    permisos: list[str] = Field(min_length=1)


class AltaRol(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    codigo: str = Field(min_length=2, max_length=40)
    nombre: str = Field(min_length=2, max_length=120)
    descripcion: str = Field(default="", max_length=500)
    permisos: list[str] = Field(default_factory=list)


class EdicionRol(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    nombre: str = Field(min_length=1, max_length=120)
    descripcion: str = Field(default="", max_length=500)


class BajaRol(BaseModel):
    model_config = ConfigDict(extra="forbid")
    contrasena: str = Field(min_length=1, max_length=200)


class AjusteCuenta(BaseModel):
    model_config = ConfigDict(extra="forbid")
    permisos: list[str] | None = None


@router.get("/api/roles")
def roles(
    _: Usuario = Depends(exige_administrador("roles.leer")),
    db: Session = Depends(obtener_db),
) -> dict:
    return servicio.listar_roles(db)


@router.get("/api/permisos")
def permisos(
    _: Usuario = Depends(exige_administrador("permisos.leer")),
    db: Session = Depends(obtener_db),
) -> dict:
    return servicio.listar_permisos(db)


@router.put("/api/usuarios/{cuenta_id}/rol")
def asignar_rol(
    cuenta_id: uuid.UUID,
    datos: CambioRol,
    actor: Usuario = Depends(exige_administrador("roles.asignar")),
    db: Session = Depends(obtener_db),
) -> dict:
    return servicio.cambiar_rol(db, actor, cuenta_id, datos.rol_codigo)


@router.put("/api/roles/{rol_codigo}/permisos")
def editar_permisos(
    rol_codigo: str,
    datos: CambioPermisos,
    actor: Usuario = Depends(exige_administrador("permisos.editar")),
    db: Session = Depends(obtener_db),
) -> dict:
    return servicio.reemplazar_permisos(db, actor, rol_codigo, datos.permisos)


@router.patch("/api/roles/{rol_codigo}")
def editar_rol(
    rol_codigo: str,
    datos: EdicionRol,
    actor: Usuario = Depends(exige_administrador("permisos.editar")),
    db: Session = Depends(obtener_db),
) -> dict:
    return servicio.editar_rol(db, actor, rol_codigo, datos.nombre, datos.descripcion)


@router.post("/api/roles", status_code=201)
def crear_rol(
    datos: AltaRol,
    actor: Usuario = Depends(exige_administrador("permisos.editar")),
    db: Session = Depends(obtener_db),
) -> dict:
    return servicio.crear_rol(db, actor, datos.codigo, datos.nombre, datos.descripcion, datos.permisos)


@router.post("/api/roles/{rol_codigo}/eliminar", status_code=204)
def eliminar_rol(
    rol_codigo: str,
    datos: BajaRol,
    actor: Usuario = Depends(exige_administrador("permisos.editar")),
    db: Session = Depends(obtener_db),
) -> None:
    servicio.eliminar_rol(db, actor, rol_codigo, datos.contrasena)


@router.put("/api/usuarios/{cuenta_id}/permisos")
def ajustar_cuenta(
    cuenta_id: uuid.UUID,
    datos: AjusteCuenta,
    actor: Usuario = Depends(exige_administrador("permisos.editar")),
    db: Session = Depends(obtener_db),
) -> dict:
    return servicio.ajustar_permisos_cuenta(db, actor, cuenta_id, datos.permisos)
