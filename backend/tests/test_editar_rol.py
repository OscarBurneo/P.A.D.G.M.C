"""HU-74: editar el nombre y la descripción de un rol."""

from uuid import uuid4

from fastapi.testclient import TestClient

from app.principal import app
from tests.conftest import CONTRASENA, ingresar


def _alta(admin: TestClient, codigo: str, nombre: str) -> None:
    respuesta = admin.post(
        "/api/roles",
        json={
            "codigo": codigo,
            "nombre": nombre,
            "descripcion": "Rol de prueba",
            "permisos": ["sesion.cerrar"],
        },
    )
    assert respuesta.status_code == 201, respuesta.text


def test_editar_rol_actualiza_nombre_y_deja_el_codigo(admin: TestClient) -> None:
    codigo = f"analista-{uuid4().hex[:8]}"
    _alta(admin, codigo, "Analista S4")
    respuesta = admin.patch(
        f"/api/roles/{codigo}",
        json={"nombre": f"Analista revisado {codigo}", "descripcion": "Consulta acotada"},
    )
    assert respuesta.status_code == 200, respuesta.text
    rol = respuesta.json()["rol"]
    assert rol["codigo"] == codigo
    assert rol["nombre"] == f"Analista revisado {codigo}"
    assert rol["descripcion"] == "Consulta acotada"
    assert "sesion.cerrar" in rol["permisos"]


def test_editar_rol_rechaza_un_nombre_duplicado_o_vacio(admin: TestClient) -> None:
    codigo = f"analista-{uuid4().hex[:8]}"
    otro = f"otro-{uuid4().hex[:8]}"
    _alta(admin, codigo, f"Analista {codigo}")
    _alta(admin, otro, f"Otro {otro}")
    duplicado = admin.patch(
        f"/api/roles/{codigo}",
        json={"nombre": f"otro {otro}", "descripcion": "Consulta acotada"},
    )
    assert duplicado.status_code == 409, duplicado.text
    assert duplicado.json()["codigo"] == "nombre_duplicado"
    vacio = admin.patch(f"/api/roles/{codigo}", json={"nombre": "   ", "descripcion": "Consulta"})
    assert vacio.status_code == 422, vacio.text
    listado = admin.get("/api/roles")
    assert listado.status_code == 200, listado.text
    analista = next(rol for rol in listado.json()["roles"] if rol["codigo"] == codigo)
    assert analista["nombre"] == f"Analista {codigo}"


def test_la_descripcion_es_obligatoria_al_crear_y_al_editar(admin: TestClient) -> None:
    codigo = f"analista-{uuid4().hex[:8]}"
    vacia = admin.post(
        "/api/roles",
        json={"codigo": codigo, "nombre": "Analista nuevo", "descripcion": "   ", "permisos": ["sesion.cerrar"]},
    )
    assert vacia.status_code == 422, vacia.text
    assert vacia.json()["codigo"] == "descripcion_vacia"
    _alta(admin, codigo, f"Analista {codigo}")
    espacios = admin.patch(f"/api/roles/{codigo}", json={"nombre": f"Analista {codigo}", "descripcion": " "})
    assert espacios.status_code == 422, espacios.text
    assert espacios.json()["codigo"] == "descripcion_vacia"
    larga = "x" * 501
    exceso = admin.patch(f"/api/roles/{codigo}", json={"nombre": f"Analista {codigo}", "descripcion": larga})
    assert exceso.status_code == 422, exceso.text
    intacto = admin.get("/api/roles")
    analista = next(rol for rol in intacto.json()["roles"] if rol["codigo"] == codigo)
    assert analista["descripcion"] == "Rol de prueba"


def test_editar_rol_exige_el_permiso_de_crear_roles(admin: TestClient) -> None:
    codigo = f"analista-{uuid4().hex[:8]}"
    _alta(admin, codigo, f"Analista {codigo}")
    creado = admin.post(
        "/api/usuarios",
        json={
            "identificador": "visor-rol",
            "correo": "visor-rol@example.com",
            "nombre": "Visor",
            "contrasena": CONTRASENA,
            "rol_codigo": "usuario",
        },
    )
    assert creado.status_code == 201, creado.text
    with TestClient(app) as cliente:
        ingresar(cliente, "visor-rol")
        negado = cliente.patch(
            f"/api/roles/{codigo}",
            json={"nombre": "Analista ajeno", "descripcion": "No debe guardarse"},
        )
    assert negado.status_code == 403, negado.text
    assert negado.json()["codigo"] == "permiso_denegado"
    intacto = admin.get("/api/roles")
    analista = next(rol for rol in intacto.json()["roles"] if rol["codigo"] == codigo)
    assert analista["nombre"] == f"Analista {codigo}"


def test_editar_rol_registra_el_antes_y_el_despues(admin: TestClient) -> None:
    codigo = f"analista-{uuid4().hex[:8]}"
    _alta(admin, codigo, "Analista S4")
    editado = admin.patch(
        f"/api/roles/{codigo}",
        json={"nombre": f"Analista revisado {codigo}", "descripcion": "Consulta acotada"},
    )
    assert editado.status_code == 200, editado.text
    eventos = admin.get("/api/auditoria", params={"operacion": "roles.editar", "entidad": codigo})
    assert eventos.status_code == 200, eventos.text
    evento = eventos.json()["eventos"][0]
    assert evento["resultado"] == "exito"
    assert evento["entidad_tipo"] == "rol"
    assert evento["antes"] == {"nombre": "Analista S4", "descripcion": "Rol de prueba"}
    assert evento["despues"] == {"nombre": f"Analista revisado {codigo}", "descripcion": "Consulta acotada"}
