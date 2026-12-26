"""La semilla completa al administrador y no altera el ajuste de otros roles."""

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.modelos import Permiso, Rol, RolPermiso, Usuario
from app.seguridad.contrasenas import generar_hash
from app.semilla import sembrar
from tests.conftest import CONTRASENA


def _eventos(db: Session) -> list:
    return db.execute(
        text(
            """
            SELECT entidad_tipo, entidad_id, antes, despues
            FROM eventos_auditoria
            WHERE operacion = 'sistema.sincronizar_admin'
            ORDER BY fecha, entidad_tipo, entidad_id
            """
        )
    ).all()


def _quitar_permiso_admin(db: Session, codigo: str) -> None:
    enlace = db.scalar(
        select(RolPermiso)
        .join(Rol, Rol.id == RolPermiso.rol_id)
        .join(Permiso, Permiso.id == RolPermiso.permiso_id)
        .where(Rol.codigo == "administrador", Permiso.codigo == codigo)
    )
    assert enlace is not None
    db.delete(enlace)
    db.commit()


def _tiene(db: Session, codigo: str) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(RolPermiso)
            .join(Rol, Rol.id == RolPermiso.rol_id)
            .join(Permiso, Permiso.id == RolPermiso.permiso_id)
            .where(Rol.codigo == "administrador", Permiso.codigo == codigo)
        )
        or 0
    )


def test_sembrar_devuelve_al_admin_el_permiso_que_le_falta(db: Session) -> None:
    _quitar_permiso_admin(db, "registros.crear")
    assert _tiene(db, "registros.crear") == 0
    sembrar(db)
    assert _tiene(db, "registros.crear") == 1
    eventos = _eventos(db)
    assert len(eventos) == 1
    assert eventos[0].entidad_tipo == "rol"
    assert eventos[0].entidad_id == "administrador"
    assert eventos[0].despues["permisos_anadidos"] == ["registros.crear"]


def test_sembrar_anula_el_ajuste_del_admin_y_lo_audita(db: Session) -> None:
    admin = db.scalar(select(Usuario).where(Usuario.identificador == "admin"))
    assert admin is not None
    admin.permisos_ajuste = ["sesion.cerrar", "mapas.ver"]
    db.commit()
    sembrar(db)
    db.refresh(admin)
    assert admin.permisos_ajuste is None
    eventos = _eventos(db)
    assert len(eventos) == 1
    assert eventos[0].entidad_tipo == "cuenta"
    assert eventos[0].entidad_id == str(admin.id)
    assert eventos[0].antes["ajuste"] == ["sesion.cerrar", "mapas.ver"]
    assert eventos[0].despues["ajuste"] is None


def test_sembrar_dos_veces_no_duplica_ni_registra_de_nuevo(db: Session) -> None:
    _quitar_permiso_admin(db, "mapas.ver_puntos")
    sembrar(db)
    assert _tiene(db, "mapas.ver_puntos") == 1
    assert len(_eventos(db)) == 1
    sembrar(db)
    assert _tiene(db, "mapas.ver_puntos") == 1
    assert len(_eventos(db)) == 1


def test_sembrar_conserva_el_ajuste_de_un_rol_distinto(db: Session) -> None:
    rol = db.scalar(select(Rol).where(Rol.codigo == "usuario"))
    assert rol is not None
    cuenta = Usuario(
        identificador="visor-semilla",
        correo="visor-semilla@example.com",
        nombre="Visor semilla",
        hash_contrasena=generar_hash(CONTRASENA),
        rol_id=rol.id,
        activo=True,
        permisos_ajuste=["sesion.cerrar", "mapas.ver"],
    )
    db.add(cuenta)
    db.commit()
    sembrar(db)
    db.refresh(cuenta)
    assert cuenta.permisos_ajuste == ["sesion.cerrar", "mapas.ver"]
    assert _eventos(db) == []
