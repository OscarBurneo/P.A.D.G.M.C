"""El rol administrador es el único que gobierna cuentas, y no se puede vaciar."""

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.textos import MENSAJE_PERMISO
from tests.conftest import CONTRASENA, ingresar


def _alta(admin: TestClient, identificador: str) -> str:
    creada = admin.post(
        "/api/usuarios",
        json={
            "identificador": identificador,
            "correo": f"{identificador}@example.com",
            "nombre": identificador,
            "contrasena": CONTRASENA,
            "rol_codigo": "usuario",
        },
    )
    assert creada.status_code == 201, creada.text
    return creada.json()["id"]


def test_otro_rol_recibe_403_aunque_el_ajuste_le_de_el_permiso(admin: TestClient) -> None:
    cuenta_id = _alta(admin, "visor-gobierno")
    ajuste = admin.put(
        f"/api/usuarios/{cuenta_id}/permisos",
        json={"permisos": ["sesion.cerrar", "usuarios.leer", "roles.leer", "permisos.leer"]},
    )
    assert ajuste.status_code == 200, ajuste.text
    admin.post("/api/auth/cerrar-sesion")
    ingresar(admin, "visor-gobierno")
    for ruta in ("/api/usuarios", "/api/roles", "/api/permisos"):
        respuesta = admin.get(ruta)
        assert respuesta.status_code == 403, respuesta.text
        assert respuesta.json()["codigo"] == "rol_no_administrador"

    admin.post("/api/auth/cerrar-sesion")
    ingresar(admin, "admin")
    otra = _alta(admin, "visor-sin-permiso")
    admin.post("/api/auth/cerrar-sesion")
    ingresar(admin, "visor-sin-permiso")
    sin_permiso = admin.get("/api/usuarios")
    assert sin_permiso.status_code == 403
    assert sin_permiso.json()["detalle"] == MENSAJE_PERMISO
    assert otra


def test_el_administrador_no_cambia_de_rol_ni_se_desactiva_si_es_el_ultimo(admin: TestClient) -> None:
    yo = admin.get("/api/auth/yo").json()
    base = {
        "nombre": yo["nombre"],
        "identificador": yo["identificador"],
        "correo": yo["correo"],
        "activo": True,
        "permisos": None,
    }
    rol = admin.put(f"/api/usuarios/{yo['id']}/ficha", json={**base, "rol_codigo": "usuario"})
    assert rol.status_code == 409, rol.text
    assert rol.json()["codigo"] == "rol_administrador_inmutable"
    baja = admin.put(f"/api/usuarios/{yo['id']}/ficha", json={**base, "rol_codigo": "administrador", "activo": False})
    assert baja.status_code == 409, baja.text
    assert baja.json()["codigo"] == "ultima_cuenta_administradora"
    directa = admin.post(f"/api/usuarios/{yo['id']}/desactivar")
    assert directa.status_code == 409
    assert directa.json()["codigo"] == "ultima_cuenta_administradora"


def test_la_ficha_audita_permisos_y_datos(admin: TestClient, db: Session) -> None:
    cuenta_id = _alta(admin, "auditoria-ficha")
    guardado = admin.put(
        f"/api/usuarios/{cuenta_id}/ficha",
        json={
            "nombre": "Nombre nuevo",
            "identificador": "auditoria-ficha",
            "correo": "auditoria-ficha@example.com",
            "rol_codigo": "usuario",
            "activo": True,
            "permisos": ["sesion.cerrar", "mapas.ver"],
        },
    )
    assert guardado.status_code == 200, guardado.text
    assert "ubicaciones.consultar" not in guardado.json()["permisos"]
    db.rollback()
    fila = db.execute(
        text(
            """
            SELECT actor_etiqueta, antes, despues
            FROM eventos_auditoria
            WHERE operacion = 'usuarios.actualizar' AND resultado = 'exito'
            ORDER BY fecha DESC
            LIMIT 1
            """
        )
    ).one()
    assert fila.actor_etiqueta == "admin"
    assert fila.antes["nombre"] == "auditoria-ficha"
    assert fila.despues["nombre"] == "Nombre nuevo"
    assert "ubicaciones.consultar" in fila.despues["permisos_quitados"]
    assert fila.antes["identificador"] == "auditoria-ficha"
