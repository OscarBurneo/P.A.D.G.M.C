"""HU-83 / PDGMC-100: ficha de un potencial socio."""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from tests.conftest import CONTRASENA, ingresar

_PUNTO_LOJA = {"latitud": -3.99313, "longitud": -79.20422}
_PUNTO_QUITO = {"latitud": -0.18070, "longitud": -78.46780}


def _cuerpo(identificador: str, **cambios) -> dict:
    base = {
        "identificador": identificador,
        "nombre": "Ana Pérez",
        "actividad_economica": "Agencia Centro",
        "provincia": "Loja",
        "canton": "Loja",
        "barrio": "San Sebastián",
        "cedula": "1712345675",
        "correo": "ana.perez@example.com",
        **_PUNTO_LOJA,
    }
    base.update(cambios)
    return base


def _reglas(respuesta) -> set[str]:
    return {error["regla"] for error in respuesta.json()["errores"]}


def test_guarda_y_aparece_en_calor_e_indicadores(admin: TestClient, db: Session) -> None:
    catalogo = admin.get("/api/socios/catalogo")
    assert catalogo.status_code == 200, catalogo.text
    cuerpo = catalogo.json()
    assert cuerpo["identificador"].startswith("PS-")
    assert "Agencia Centro" in cuerpo["actividades"]
    assert any(item["nombre"] == "Loja" for item in cuerpo["provincias"])
    assert {"provincia": "Loja", "canton": "Loja"} in cuerpo["cantones"]
    assert "provincia" in cuerpo["nota_territorio"].casefold()

    alta = admin.post("/api/socios", json=_cuerpo(cuerpo["identificador"]))
    assert alta.status_code == 201, alta.text
    guardado = alta.json()
    assert guardado["ubicacion"]["barrio"] == "San Sebastián"
    assert guardado["ubicacion"]["cedula"] == "1712345675"
    assert guardado["ubicacion"]["correo"] == "ana.perez@example.com"
    assert guardado["ubicacion"]["actividad_economica"] == "Agencia Centro"
    assert guardado["ubicacion"]["agencia"] == "Agencia Centro"

    calor = admin.get("/api/mapas/calor")
    assert calor.status_code == 200, calor.text
    assert calor.json()["total_registros"] == 1
    resumen = admin.get("/api/dashboard/resumen")
    assert resumen.json()["kpis"]["total"] == 1
    assert resumen.json()["provincias"][0]["nombre"] == "Loja"

    db.rollback()
    auditoria = db.execute(
        text(
            """
            SELECT resultado
            FROM eventos_auditoria
            WHERE operacion = 'ubicacion.registrar' AND resultado = 'exito'
            """
        )
    ).scalar()
    assert auditoria == "exito"
    fila = db.execute(
        text(
            """
            SELECT lote_id, atributos_socio->>'barrio' AS barrio
            FROM ubicaciones
            WHERE id = CAST(:id AS uuid)
            """
        ),
        {"id": guardado["id"]},
    ).one()
    assert fila.lote_id is None
    assert fila.barrio == "San Sebastián"


def test_no_guarda_si_falla_la_validacion_y_marca_el_campo(admin: TestClient, db: Session) -> None:
    largo = admin.post("/api/socios", json=_cuerpo("PS-LARGO", nombre="N" * 61))
    assert largo.status_code == 422, largo.text
    assert any(error["campo"] == "nombre" for error in largo.json()["errores"])

    barrio = admin.post("/api/socios", json=_cuerpo("PS-BARRIO", barrio="  "))
    assert barrio.status_code == 422
    assert "obligatorio_barrio" in _reglas(barrio)

    fuera = admin.post("/api/socios", json=_cuerpo("PS-FUERA", **{"latitud": 40, "longitud": -70}))
    assert fuera.status_code == 422
    assert "coordenada_fuera_de_ecuador" in _reglas(fuera)

    otra = admin.post("/api/socios", json=_cuerpo("PS-OTRA", **_PUNTO_QUITO))
    assert otra.status_code == 422, otra.text
    assert "provincia_no_coincide" in _reglas(otra)
    assert any(error["campo"] == "provincia" for error in otra.json()["errores"])

    db.rollback()
    assert db.execute(text("SELECT count(*) FROM ubicaciones")).scalar() == 0


def test_rechaza_duplicado_lista_busca_y_elimina(admin: TestClient, db: Session) -> None:
    primero = admin.post("/api/socios", json=_cuerpo("PS-DUP-1", barrio="Centro"))
    assert primero.status_code == 201, primero.text
    repetido = admin.post("/api/socios", json=_cuerpo("PS-DUP-1", barrio="Otro", latitud=-3.98, longitud=-79.19))
    assert repetido.status_code == 422, repetido.text
    assert "identificador_duplicado" in _reglas(repetido)

    lista = admin.get("/api/socios/recientes", params={"texto": "Centro"})
    assert lista.status_code == 200, lista.text
    assert len(lista.json()["registros"]) == 1
    assert lista.json()["registros"][0]["nombre"] == "Ana Pérez"
    assert admin.get("/api/socios/recientes", params={"texto": "no-existe"}).json()["registros"] == []

    baja = admin.delete(f"/api/socios/{primero.json()['id']}")
    assert baja.status_code == 204, baja.text
    assert admin.get("/api/mapas/calor").json()["total_registros"] == 0
    db.rollback()
    assert (
        db.execute(text("SELECT resultado FROM eventos_auditoria WHERE operacion = 'ubicacion.eliminar'")).scalar()
        == "exito"
    )
    assert db.execute(text("SELECT count(*) FROM ubicaciones")).scalar() == 0


def test_provincia_del_punto_usa_el_limite_provincial(admin: TestClient) -> None:
    loja = admin.get("/api/socios/provincia", params={"latitud": -3.99313, "longitud": -79.20422})
    assert loja.status_code == 200, loja.text
    assert loja.json()["provincia"]["nombre"] == "Loja"
    fuera = admin.get("/api/socios/provincia", params={"latitud": 40, "longitud": -70})
    assert fuera.status_code == 200, fuera.text
    assert fuera.json()["provincia"] is None
    invalida = admin.get("/api/socios/provincia", params={"latitud": 91, "longitud": 0})
    assert invalida.status_code == 422


def test_sin_permiso_no_registra(admin: TestClient) -> None:
    creado = admin.post(
        "/api/usuarios",
        json={
            "identificador": "visorficha",
            "correo": "visorficha@example.com",
            "nombre": "Visor de ficha",
            "contrasena": CONTRASENA,
            "rol_codigo": "usuario",
        },
    )
    assert creado.status_code == 201, creado.text
    with TestClient(admin.app) as visita:
        ingresar(visita, "visorficha")
        assert visita.get("/api/socios/catalogo").status_code == 200
        assert visita.get("/api/socios/recientes").status_code == 403
        alta = visita.post("/api/socios", json=_cuerpo("PS-NO"))
        assert alta.status_code == 403, alta.text
        assert visita.delete(f"/api/socios/{uuid.uuid4()}").status_code == 403
