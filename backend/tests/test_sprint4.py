"""Sprint 4: listado, ficha, avisos, mapa por indicador y roles."""

from fastapi.testclient import TestClient

from app.principal import app
from tests.conftest import CONTRASENA, ingresar
from tests.test_importaciones import _cargar, _csv, _fila


def _publicar(admin: TestClient) -> None:
    lote = _cargar(
        admin,
        _csv(
            [_fila("S4-1", nombre="Ana Pérez"), _fila("S4-2", nombre="Luis Mora", latitud="-3.98", longitud="-79.19")]
        ),
    )
    assert admin.post(f"/api/importaciones/{lote['id']}/publicar").status_code == 200


def test_listado_paginado_no_trae_datos_personales(admin: TestClient) -> None:
    _publicar(admin)
    respuesta = admin.get("/api/ubicaciones/registros", params={"limite": 1, "pagina": 1, "provincia": "Loja"})
    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["total"] == 2
    assert cuerpo["paginas"] == 2
    assert len(cuerpo["registros"]) == 1
    assert cuerpo["con_coordenadas"] is True
    assert "ana" not in respuesta.text.casefold()
    assert "s4-1" not in respuesta.text.casefold()
    with TestClient(app) as anonimo:
        assert anonimo.get("/api/ubicaciones/registros").status_code == 401


def test_ficha_solo_para_el_detalle_autorizado(admin: TestClient) -> None:
    _publicar(admin)
    puntos = admin.get("/api/mapas/puntos").json()["puntos"]
    assert all("nombre" not in punto for punto in puntos)
    ficha = admin.get(f"/api/ubicaciones/{puntos[0]['id']}/detalle")
    assert ficha.status_code == 200, ficha.text
    assert ficha.json()["nombre"]
    assert ficha.json()["identificador_socio"]
    creado = admin.post(
        "/api/usuarios",
        json={
            "identificador": "visor4",
            "correo": "visor4@example.com",
            "nombre": "Visor",
            "contrasena": CONTRASENA,
            "rol_codigo": "usuario",
        },
    )
    assert creado.status_code == 201, creado.text
    with TestClient(app) as cliente:
        ingresar(cliente, "visor4")
        assert cliente.get("/api/mapas/puntos").status_code == 403
        assert cliente.get("/api/mapas/calor").status_code == 200
        assert cliente.get(f"/api/ubicaciones/{puntos[0]['id']}/detalle").status_code == 403
        lista = cliente.get("/api/ubicaciones/registros")
        assert lista.status_code == 200
        assert lista.json()["con_coordenadas"] is False
        assert "longitud" not in lista.text


def test_avisos_y_mapa_sintetico(admin: TestClient) -> None:
    _publicar(admin)
    avisos = admin.get("/api/avisos")
    assert avisos.status_code == 200, avisos.text
    tarjeta = next(aviso for aviso in avisos.json()["avisos"] if "terminó correctamente" in aviso["texto"])
    assert tarjeta["titulo"] == "Importación terminada"
    assert tarjeta["mensaje"] == tarjeta["texto"]
    assert tarjeta["tipo"] == "exito"
    assert tarjeta["leida"] is False
    assert tarjeta["fecha"]
    mapa = admin.get("/api/dashboard/mapa", params={"indicador": "mora"})
    assert mapa.status_code == 200, mapa.text
    assert mapa.json()["sintetico"] is False
    assert mapa.json()["regla"] == "PAR 30 = (Vencido + NDI) / Cartera Total"
    assert "identificador_socio" not in mapa.text
    total = admin.get("/api/dashboard/mapa", params={"indicador": "total"})
    assert total.json()["sintetico"] is False
    assert admin.get("/api/dashboard/mapa", params={"indicador": "otro"}).status_code == 422
    calor = admin.get("/api/mapas/calor")
    assert calor.headers["Server-Timing"].startswith("app;dur=")


def test_roles_protegidos_y_ajuste_por_cuenta(admin: TestClient) -> None:
    alta = admin.post(
        "/api/roles",
        json={
            "codigo": "analista-s4",
            "nombre": "Analista S4",
            "descripcion": "Prueba",
            "permisos": ["sesion.cerrar", "mapas.ver"],
        },
    )
    assert alta.status_code == 201, alta.text
    assert alta.json()["rol"]["codigo"] == "analista-s4"
    sin_clave = admin.post("/api/roles/analista-s4/eliminar", json={"contrasena": "incorrecta"})
    assert sin_clave.status_code == 401
    protegido = admin.post("/api/roles/administrador/eliminar", json={"contrasena": CONTRASENA})
    assert protegido.status_code == 409
    creado = admin.post(
        "/api/usuarios",
        json={
            "identificador": "visor-s4",
            "correo": "visor-s4@example.com",
            "nombre": "Visor S4",
            "contrasena": CONTRASENA,
            "rol_codigo": "usuario",
        },
    )
    assert creado.status_code == 201, creado.text
    ajuste = admin.put(
        f"/api/usuarios/{creado.json()['id']}/permisos",
        json={"permisos": ["sesion.cerrar", "mapas.ver"]},
    )
    assert ajuste.status_code == 200, ajuste.text
    assert ajuste.json()["rol"]["codigo"] == "usuario"
    assert ajuste.json()["permisos"] == ["mapas.ver", "sesion.cerrar"]
    borrado = admin.post("/api/roles/analista-s4/eliminar", json={"contrasena": CONTRASENA})
    assert borrado.status_code == 204, borrado.text


def test_el_ajuste_no_deja_al_administrador_sin_gobierno_y_null_restaura(admin: TestClient) -> None:
    yo = admin.get("/api/auth/yo")
    assert yo.status_code == 200, yo.text
    admin_id = yo.json()["id"]
    rechazo = admin.put(
        f"/api/usuarios/{admin_id}/permisos",
        json={"permisos": ["sesion.cerrar", "mapas.ver"]},
    )
    assert rechazo.status_code == 409, rechazo.text
    assert rechazo.json()["codigo"] == "permisos_irrevocables"
    assert admin.get("/api/auth/yo").json()["ajuste_permisos"] is None

    creado = admin.post(
        "/api/usuarios",
        json={
            "identificador": "ajuste-s4",
            "correo": "ajuste-s4@example.com",
            "nombre": "Ajuste S4",
            "contrasena": CONTRASENA,
            "rol_codigo": "usuario",
        },
    )
    assert creado.status_code == 201, creado.text
    cuenta_id = creado.json()["id"]
    ajuste = admin.put(
        f"/api/usuarios/{cuenta_id}/permisos",
        json={"permisos": ["sesion.cerrar", "mapas.ver"]},
    )
    assert ajuste.status_code == 200, ajuste.text
    assert ajuste.json()["ajuste_permisos"] == ["mapas.ver", "sesion.cerrar"]
    restaurado = admin.put(f"/api/usuarios/{cuenta_id}/permisos", json={"permisos": None})
    assert restaurado.status_code == 200, restaurado.text
    assert restaurado.json()["ajuste_permisos"] is None
    assert restaurado.json()["rol"]["codigo"] == "usuario"
    assert "ubicaciones.consultar" in restaurado.json()["permisos"]
