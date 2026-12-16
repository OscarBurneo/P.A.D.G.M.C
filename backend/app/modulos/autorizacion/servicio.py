"""Cambios de rol y de permisos. El efecto se lee en la siguiente solicitud."""

import uuid

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload

from app.catalogo import (
    ESTADO_PENDIENTE,
    PERMISOS_IRREVOCABLES_ADMINISTRADOR,
    PERMISOS_OBLIGATORIOS_EN_TODO_ROL,
)
from app.errores import ErrorAplicacion
from app.modelos import MatrizAcceso, Permiso, Rol, Usuario
from app.modulos.auditoria.servicio import registrar
from app.modulos.auth.servicio import a_publico, ahora_utc
from app.politica_cuentas import es_ultimo_administrador_activo, proteccion_activa


def listar_roles(db: Session) -> dict:
    roles = db.scalars(select(Rol).options(selectinload(Rol.permisos)).order_by(Rol.codigo)).all()
    return {
        "estado_aprobacion": ESTADO_PENDIENTE,
        "pendiente": "P-09",
        "matriz": _vigente(db),
        "roles": [_rol(rol) for rol in roles],
        "nota": "Propuesta MVP: permisos por rol, sin excepciones por cuenta.",
    }


def listar_permisos(db: Session) -> dict:
    permisos = db.scalars(select(Permiso).order_by(Permiso.modulo, Permiso.codigo)).all()
    return {
        "estado_aprobacion": ESTADO_PENDIENTE,
        "pendiente": "P-02",
        "matriz": _vigente(db),
        "permisos": [
            {
                "codigo": permiso.codigo,
                "nombre": permiso.nombre,
                "descripcion": permiso.descripcion,
                "modulo": permiso.modulo,
            }
            for permiso in permisos
        ],
    }


def cambiar_rol(db: Session, actor: Usuario, cuenta_id: uuid.UUID, rol_codigo: str) -> dict:
    actor_id, actor_etiqueta = actor.id, actor.identificador
    cuenta = db.scalar(select(Usuario).options(selectinload(Usuario.rol)).where(Usuario.id == cuenta_id))
    if cuenta is None:
        raise ErrorAplicacion(404, "La cuenta no existe.", "cuenta_inexistente")
    rol = db.scalar(select(Rol).where(Rol.codigo == rol_codigo.strip().casefold()))
    if rol is None:
        _fallo(
            db,
            actor_id,
            actor_etiqueta,
            str(cuenta.id),
            "rol_inexistente",
            "El rol no está en el catálogo.",
            antes={"rol": cuenta.rol.codigo},
        )
    if cuenta.rol_id == rol.id:
        return a_publico(cuenta, incluir_permisos=False)
    if cuenta.rol.codigo == "administrador" and rol.codigo != "administrador":
        _fallo(
            db,
            actor_id,
            actor_etiqueta,
            str(cuenta.id),
            "rol_administrador_inmutable",
            "Un usuario con rol administrador no puede cambiar de rol.",
            antes={"rol": cuenta.rol.codigo},
            despues={"rol": cuenta.rol.codigo},
            estado=409,
        )
    if proteccion_activa(db) and es_ultimo_administrador_activo(db, cuenta) and rol.codigo != "administrador":
        _fallo(
            db,
            actor_id,
            actor_etiqueta,
            str(cuenta.id),
            "ultima_cuenta_administradora",
            "No se puede cambiar el rol de la última cuenta administradora activa.",
            antes={"rol": cuenta.rol.codigo},
            despues={"rol": cuenta.rol.codigo},
            estado=409,
        )
    anterior = cuenta.rol.codigo
    cuenta.rol_id = rol.id
    cuenta.rol = rol
    cuenta.actualizado_en = ahora_utc()
    registrar(
        db,
        actor_tipo="usuario",
        actor_id=actor_id,
        actor_etiqueta=actor_etiqueta,
        operacion="roles.asignar",
        entidad_tipo="cuenta",
        entidad_id=str(cuenta.id),
        resultado="exito",
        antes={"rol": anterior},
        despues={"rol": rol.codigo},
        mensaje="Rol actualizado. El cambio aplica en la siguiente solicitud.",
    )
    db.commit()
    return a_publico(cuenta, incluir_permisos=False)


def reemplazar_permisos(db: Session, actor: Usuario, rol_codigo: str, codigos: list[str]) -> dict:
    _solo_administrador(actor)
    actor_id, actor_etiqueta = actor.id, actor.identificador
    rol = db.scalar(select(Rol).options(selectinload(Rol.permisos)).where(Rol.codigo == rol_codigo.strip().casefold()))
    if rol is None:
        raise ErrorAplicacion(404, "El rol no existe.", "rol_inexistente")
    unicos: list[str] = []
    vistos: set[str] = set()
    for codigo in codigos:
        limpio = codigo.strip()
        if limpio and limpio not in vistos:
            vistos.add(limpio)
            unicos.append(limpio)
    conocidos = set(db.scalars(select(Permiso.codigo)).all())
    if any(codigo not in conocidos for codigo in unicos):
        _fallo_permiso(
            db,
            actor_id,
            actor_etiqueta,
            rol.codigo,
            "permiso_desconocido",
            "Hay permisos que no están en el catálogo.",
            antes={"permisos": sorted(permiso.codigo for permiso in rol.permisos)},
            despues={"permisos": sorted(unicos)},
        )
    if not PERMISOS_OBLIGATORIOS_EN_TODO_ROL.issubset(unicos):
        _fallo_permiso(
            db,
            actor_id,
            actor_etiqueta,
            rol.codigo,
            "cierre_de_sesion_obligatorio",
            "Toda cuenta debe poder cerrar su propia sesión.",
            antes={"permisos": sorted(permiso.codigo for permiso in rol.permisos)},
            despues={"permisos": sorted(unicos)},
            estado=409,
        )
    if rol.codigo == "administrador" and not PERMISOS_IRREVOCABLES_ADMINISTRADOR.issubset(unicos):
        _fallo_permiso(
            db,
            actor_id,
            actor_etiqueta,
            rol.codigo,
            "permisos_irrevocables",
            "No se pueden retirar los permisos que evitan bloquear la administración.",
            antes={"permisos": sorted(permiso.codigo for permiso in rol.permisos)},
            despues={"permisos": sorted(unicos)},
            estado=409,
        )
    antes = sorted(permiso.codigo for permiso in rol.permisos)
    despues = sorted(unicos)
    if antes == despues:
        return {"rol": _rol(rol), "sin_cambios": True, "matriz": _vigente(db)}
    nuevos = list(db.scalars(select(Permiso).where(Permiso.codigo.in_(despues))).all())
    rol.permisos = nuevos
    db.flush()
    version = _publicar(db)
    registrar(
        db,
        actor_tipo="usuario",
        actor_id=actor_id,
        actor_etiqueta=actor_etiqueta,
        operacion="permisos.editar",
        entidad_tipo="rol",
        entidad_id=rol.codigo,
        resultado="exito",
        antes={"permisos": antes},
        despues={"permisos": despues, "version_matriz": version},
        mensaje="Permisos actualizados. El cambio aplica en la siguiente solicitud.",
    )
    db.commit()
    db.refresh(rol)
    return {"rol": _rol(rol), "sin_cambios": False, "matriz": _vigente(db)}


def _descripcion_de_escritura(descripcion: str) -> str:
    limpia = descripcion.strip()
    if not limpia:
        raise ErrorAplicacion(422, "La descripción del rol es obligatoria.", "descripcion_vacia")
    if len(limpia) > 500:
        raise ErrorAplicacion(422, "La descripción del rol admite como máximo 500 caracteres.", "descripcion_larga")
    return limpia


def crear_rol(db: Session, actor: Usuario, codigo: str, nombre: str, descripcion: str, codigos: list[str]) -> dict:
    _solo_administrador(actor)
    texto = _descripcion_de_escritura(descripcion)
    limpio = codigo.strip().casefold().replace(" ", "-")
    if limpio == "administrador" or db.scalar(select(Rol.id).where(Rol.codigo == limpio)):
        raise ErrorAplicacion(409, "Ese código de rol no está disponible.", "rol_duplicado")
    permisos = _permisos_validos(db, codigos)
    rol = Rol(codigo=limpio, nombre=nombre.strip(), descripcion=texto)
    rol.permisos = permisos
    db.add(rol)
    db.flush()
    registrar(
        db,
        actor_tipo="usuario",
        actor_id=actor.id,
        actor_etiqueta=actor.identificador,
        operacion="roles.crear",
        entidad_tipo="rol",
        entidad_id=rol.codigo,
        resultado="exito",
        despues={"permisos": sorted(item.codigo for item in permisos)},
        mensaje="Rol creado. Sigue pendiente de aprobación del catálogo.",
    )
    db.commit()
    return {"rol": _rol(rol)}


def editar_rol(db: Session, actor: Usuario, codigo: str, nombre: str, descripcion: str) -> dict:
    _solo_administrador(actor)
    limpio = codigo.strip().casefold()
    rol = db.scalar(select(Rol).options(selectinload(Rol.permisos)).where(Rol.codigo == limpio))
    if rol is None:
        raise ErrorAplicacion(404, "El rol no existe.", "rol_inexistente")
    texto = _descripcion_de_escritura(descripcion)
    nombre_limpio = " ".join(nombre.split())
    if not nombre_limpio:
        raise ErrorAplicacion(422, "El nombre del rol no puede quedar vacío.", "nombre_vacio")
    duplicado = db.scalar(select(Rol.id).where(func.lower(Rol.nombre) == nombre_limpio.casefold(), Rol.id != rol.id))
    if duplicado is not None:
        raise ErrorAplicacion(409, "Ya hay un rol con ese nombre.", "nombre_duplicado")
    antes = {"nombre": rol.nombre, "descripcion": rol.descripcion}
    despues = {"nombre": nombre_limpio, "descripcion": texto}
    if antes == despues:
        return {"rol": _rol(rol), "sin_cambios": True}
    rol.nombre = nombre_limpio
    rol.descripcion = despues["descripcion"]
    registrar(
        db,
        actor_tipo="usuario",
        actor_id=actor.id,
        actor_etiqueta=actor.identificador,
        operacion="roles.editar",
        entidad_tipo="rol",
        entidad_id=rol.codigo,
        resultado="exito",
        antes=antes,
        despues=despues,
        mensaje="Nombre y descripción del rol actualizados.",
    )
    db.commit()
    db.refresh(rol)
    return {"rol": _rol(rol), "sin_cambios": False}


def eliminar_rol(db: Session, actor: Usuario, codigo: str, contrasena: str) -> None:
    from app.seguridad.contrasenas import verificar

    _solo_administrador(actor)
    if not verificar(actor.hash_contrasena, contrasena):
        raise ErrorAplicacion(401, "La contraseña no coincide.", "contrasena_incorrecta")
    limpio = codigo.strip().casefold()
    if limpio == "administrador":
        raise ErrorAplicacion(409, "El rol administrador está protegido y no se elimina.", "rol_protegido")
    rol = db.scalar(select(Rol).where(Rol.codigo == limpio))
    if rol is None:
        raise ErrorAplicacion(404, "El rol no existe.", "rol_inexistente")
    if db.scalar(select(Usuario.id).where(Usuario.rol_id == rol.id)):
        raise ErrorAplicacion(409, "Hay cuentas con ese rol. Cámbielas antes de eliminarlo.", "rol_en_uso")
    db.delete(rol)
    registrar(
        db,
        actor_tipo="usuario",
        actor_id=actor.id,
        actor_etiqueta=actor.identificador,
        operacion="roles.eliminar",
        entidad_tipo="rol",
        entidad_id=limpio,
        resultado="exito",
        mensaje="Rol eliminado tras confirmar la contraseña.",
    )
    db.commit()


def ajustar_permisos_cuenta(db: Session, actor: Usuario, cuenta_id: uuid.UUID, codigos: list[str] | None) -> dict:
    _solo_administrador(actor)
    cuenta = db.scalar(select(Usuario).options(selectinload(Usuario.rol)).where(Usuario.id == cuenta_id))
    if cuenta is None:
        raise ErrorAplicacion(404, "La cuenta no existe.", "cuenta_inexistente")
    anterior = cuenta.rol.codigo
    if codigos is None:
        cuenta.permisos_ajuste = None
    else:
        if cuenta.rol.codigo == "administrador":
            raise ErrorAplicacion(
                409,
                "Una cuenta administradora no admite un ajuste de permisos. Conserva los de su rol.",
                "permisos_irrevocables",
            )
        permisos = _permisos_validos(db, codigos)
        cuenta.permisos_ajuste = sorted(item.codigo for item in permisos)
    cuenta.actualizado_en = ahora_utc()
    if cuenta.rol.codigo != anterior:
        raise ErrorAplicacion(500, "El ajuste no puede cambiar el rol.", "rol_alterado")
    registrar(
        db,
        actor_tipo="usuario",
        actor_id=actor.id,
        actor_etiqueta=actor.identificador,
        operacion="permisos.ajustar_cuenta",
        entidad_tipo="cuenta",
        entidad_id=str(cuenta.id),
        resultado="exito",
        despues={"rol": cuenta.rol.codigo, "ajuste": cuenta.permisos_ajuste},
        mensaje="Permisos de la cuenta ajustados sin cambiar su rol.",
    )
    db.commit()
    return a_publico(cuenta, incluir_permisos=True)


def _solo_administrador(actor: Usuario) -> None:
    if actor.rol.codigo != "administrador":
        raise ErrorAplicacion(403, "Solo el rol administrador puede modificar roles.", "rol_protegido")


def _permisos_validos(db: Session, codigos: list[str]) -> list[Permiso]:
    unicos: list[str] = []
    vistos: set[str] = set()
    for codigo in codigos:
        limpio = codigo.strip()
        if limpio and limpio not in vistos:
            vistos.add(limpio)
            unicos.append(limpio)
    if "sesion.cerrar" not in vistos:
        unicos.append("sesion.cerrar")
    encontrados = list(db.scalars(select(Permiso).where(Permiso.codigo.in_(unicos))).all())
    if len(encontrados) != len(unicos):
        raise ErrorAplicacion(422, "Hay permisos que no están en el catálogo.", "permiso_desconocido")
    return encontrados


def _publicar(db: Session) -> str:
    db.execute(update(MatrizAcceso).values(vigente=False))
    total = db.scalar(select(func_count()))
    version = f"0.1.{int(total or 0)}-propuesta"
    db.add(
        MatrizAcceso(
            version=version,
            vigente=True,
            estado_aprobacion=ESTADO_PENDIENTE,
            descripcion="Cambio de permisos por rol. Pendiente de aprobación.",
            contenido=_contenido(db),
            creada_en=ahora_utc(),
        )
    )
    db.flush()
    return version


def func_count():
    from sqlalchemy import func

    return func.count(MatrizAcceso.id)


def _contenido(db: Session) -> dict:
    roles = db.scalars(select(Rol).options(selectinload(Rol.permisos))).all()
    return {
        "roles": {rol.codigo: sorted(permiso.codigo for permiso in rol.permisos) for rol in roles},
        "excepciones_por_cuenta": False,
    }


def _vigente(db: Session) -> dict | None:
    matriz = db.scalar(select(MatrizAcceso).where(MatrizAcceso.vigente.is_(True)))
    if matriz is None:
        return None
    return {
        "version": matriz.version,
        "estado_aprobacion": matriz.estado_aprobacion,
        "descripcion": matriz.descripcion,
        "contenido": matriz.contenido,
    }


def _rol(rol: Rol) -> dict:
    return {
        "codigo": rol.codigo,
        "nombre": rol.nombre,
        "descripcion": rol.descripcion,
        "permisos": sorted(permiso.codigo for permiso in rol.permisos),
    }


def _fallo(
    db: Session,
    actor_id: uuid.UUID,
    actor_etiqueta: str,
    entidad_id: str,
    codigo: str,
    mensaje: str,
    *,
    antes: dict | None = None,
    despues: dict | None = None,
    estado: int = 422,
) -> None:
    registrar(
        db,
        actor_tipo="usuario",
        actor_id=actor_id,
        actor_etiqueta=actor_etiqueta,
        operacion="roles.asignar",
        entidad_tipo="cuenta",
        entidad_id=entidad_id,
        resultado="fallo",
        codigo_error=codigo,
        antes=antes,
        despues=despues,
        mensaje=mensaje,
    )
    db.commit()
    raise ErrorAplicacion(estado, mensaje, codigo)


def _fallo_permiso(
    db: Session,
    actor_id: uuid.UUID,
    actor_etiqueta: str,
    rol_codigo: str,
    codigo: str,
    mensaje: str,
    *,
    antes: dict | None = None,
    despues: dict | None = None,
    estado: int = 422,
) -> None:
    registrar(
        db,
        actor_tipo="usuario",
        actor_id=actor_id,
        actor_etiqueta=actor_etiqueta,
        operacion="permisos.editar",
        entidad_tipo="rol",
        entidad_id=rol_codigo,
        resultado="fallo",
        codigo_error=codigo,
        antes=antes,
        despues=despues,
        mensaje=mensaje,
    )
    db.commit()
    raise ErrorAplicacion(estado, mensaje, codigo)
