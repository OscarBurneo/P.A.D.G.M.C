"""HU-85: sincronización Oracle → PostGIS con un lector simulado."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modulos.sincronizacion.conector import (
    MENSAJE_NO_CONFIGURADO,
    MENSAJE_NO_DISPONIBLE,
    ErrorOracle,
    InstantaneaCoac,
    fijar_lector,
)
from tests.conftest import CONTRASENA, ingresar

SOCIO = {
    "numero_socio": "SOC-000001",
    "codigo_zona": "Z-LOJA-01",
    "provincia": "Loja",
    "canton": "Loja",
    "parroquia": "El Sagrario",
    "poblacion_inec": 12000,
    "hogares_negocios_inec": 3400,
    "latitud": -3.99313,
    "longitud": -79.20422,
    "genero": "F",
    "fecha_nacimiento": "1990-04-12",
    "etnia": "Mestizo",
    "nivel_instruccion": "Superior",
    "cabeza_hogar": "S",
    "recibio_capacitacion": "N",
    "saldo_ahorros": 150.5,
    "monto_dpf": 0,
    "tiene_ahorro_activo": "S",
    "tiene_dpf_activo": "N",
    "tiene_credito_vigente": "S",
}

SUCURSAL = {
    "csucursal": "SUC-01",
    "nombre_agencia": "Agencia Centro",
    "codigo_zona": "Z-LOJA-01",
    "provincia": "Loja",
    "canton": "Loja",
    "parroquia": "El Sagrario",
    "latitud": -3.99000,
    "longitud": -79.20000,
    "poblacion_inec": 12000,
    "hogares_negocios_inec": 3400,
    "latitud_centroide": -3.99100,
    "longitud_centroide": -79.20100,
}

CARTERA = {
    "id_credito": "CR-0001",
    "numero_socio": "SOC-000001",
    "csucursal": "SUC-01",
    "codigo_zona": "Z-LOJA-01",
    "provincia": "Loja",
    "canton": "Loja",
    "parroquia": "El Sagrario",
    "latitud": -3.99313,
    "longitud": -79.20422,
    "tipo_credito": "Consumo",
    "saldo_cartera": 1000,
    "saldo_vencido": 80,
    "saldo_ndi": 20,
    "dias_mora": 35,
    "provision": 50,
    "estado_credito": "VIGENTE",
    "fecha_corte": "2025-12-31",
}

VISITA = {
    "id_visita": "VI-0001",
    "numero_socio": "SOC-000001",
    "csucursal": "SUC-01",
    "codigo_zona": "Z-LOJA-01",
    "provincia": "Loja",
    "canton": "Loja",
    "parroquia": "El Sagrario",
    "latitud": -3.99313,
    "longitud": -79.20422,
    "codigo_oficial": "OF-01",
    "fecha_visita": "2025-11-02",
    "resultado": "Colocado",
    "monto_colocado": 400,
}


class LectorMemoria:
    def __init__(self, instantanea: InstantaneaCoac | None = None, error: ErrorOracle | None = None) -> None:
        self.instantanea = instantanea or InstantaneaCoac(
            socios=[dict(SOCIO)],
            cartera=[dict(CARTERA)],
            sucursales=[dict(SUCURSAL)],
            visitas=[dict(VISITA)],
        )
        self.error = error
        self.lecturas = 0

    def leer(self) -> InstantaneaCoac:
        self.lecturas += 1
        if self.error is not None:
            raise self.error
        return self.instantanea


def setup_function() -> None:
    fijar_lector(None)


def teardown_function() -> None:
    fijar_lector(None)


def test_salud_arranca_aunque_oracle_no_este_configurado(cliente: TestClient) -> None:
    respuesta = cliente.get("/api/salud")
    assert respuesta.status_code == 200
    estado = cliente.get("/api/sincronizacion/oracle")
    assert estado.status_code == 401


def test_sincronizacion_exige_permiso(cliente: TestClient, admin: TestClient) -> None:
    creado = admin.post(
        "/api/usuarios",
        json={
            "identificador": "analista",
            "correo": "analista@example.com",
            "nombre": "Analista de prueba",
            "contrasena": CONTRASENA,
            "rol_codigo": "usuario",
        },
    )
    assert creado.status_code == 201, creado.text
    ingresar(cliente, "analista")
    assert cliente.get("/api/sincronizacion/oracle").status_code == 403
    assert cliente.post("/api/sincronizacion/oracle").status_code == 403


def test_oracle_no_configurado_responde_en_espanol(admin: TestClient) -> None:
    fijar_lector(None)
    consulta = admin.get("/api/sincronizacion/oracle")
    assert consulta.status_code == 200
    assert consulta.json()["configurado"] is False
    assert "Oracle no está configurado" in consulta.json()["mensaje"]
    respuesta = admin.post("/api/sincronizacion/oracle")
    assert respuesta.status_code == 503
    assert respuesta.json()["codigo"] == "oracle_no_configurado"
    assert respuesta.json()["detalle"] == MENSAJE_NO_CONFIGURADO


def test_oracle_no_disponible_registra_lote_fallido(admin: TestClient, db: Session) -> None:
    fijar_lector(LectorMemoria(error=ErrorOracle(503, MENSAJE_NO_DISPONIBLE, "oracle_no_disponible")))
    respuesta = admin.post("/api/sincronizacion/oracle")
    assert respuesta.status_code == 503
    assert respuesta.json()["detalle"] == MENSAJE_NO_DISPONIBLE
    lote = db.execute(text("SELECT estado, mensaje FROM lotes_sincronizacion")).one()
    assert lote.estado == "fallido"
    assert "Oracle no responde" in lote.mensaje
    evento = db.execute(
        text(
            """
            SELECT operacion, resultado, codigo_error, actor_etiqueta
            FROM eventos_auditoria
            WHERE operacion = 'sincronizacion.oracle'
            """
        )
    ).one()
    assert evento.resultado == "fallo"
    assert evento.codigo_error == "oracle_no_disponible"
    assert evento.actor_etiqueta == "admin"


def test_sincronizacion_exitosa_idempotente_y_auditable(admin: TestClient, db: Session) -> None:
    lector = LectorMemoria()
    fijar_lector(lector)
    primera = admin.post("/api/sincronizacion/oracle")
    assert primera.status_code == 200, primera.text
    cuerpo = primera.json()
    assert cuerpo["estado_codigo"] == "completado"
    assert cuerpo["conteos"]["socios_insertados"] == 1
    assert cuerpo["conteos"]["socios_actualizados"] == 0
    assert cuerpo["conteos"]["cartera"] == 1
    assert cuerpo["conteos"]["visitas"] == 1
    lote_id = cuerpo["id"]

    socios = db.execute(text("SELECT count(*) FROM coac_socios")).scalar()
    ubicaciones = db.execute(
        text("SELECT count(*) FROM ubicaciones WHERE atributos_socio->>'origen' = 'oracle'")
    ).scalar()
    cartera = db.execute(
        text("SELECT saldo_vencido, saldo_ndi, saldo_cartera FROM coac_cartera WHERE id_credito = 'CR-0001'")
    ).one()
    visitas = db.execute(text("SELECT resultado FROM coac_visitas WHERE id_visita = 'VI-0001'")).scalar()
    zona = db.execute(text("SELECT parroquia FROM coac_zonas WHERE codigo_zona = 'Z-LOJA-01'")).scalar()
    sucursal = db.execute(text("SELECT nombre_agencia FROM coac_sucursales WHERE csucursal = 'SUC-01'")).scalar()
    assert socios == 1
    assert ubicaciones == 1
    assert float(cartera.saldo_vencido) == 80
    assert float(cartera.saldo_ndi) == 20
    assert visitas == "Colocado"
    assert zona == "El Sagrario"
    assert sucursal == "Agencia Centro"

    fuente = admin.get("/api/importaciones")
    assert fuente.status_code == 200
    lotes = fuente.json()["lotes"]
    assert any(item["fuente"] == "ORACLE" and item["estado_codigo"] == "completado" for item in lotes)

    evento = db.execute(
        text(
            """
            SELECT resultado, despues
            FROM eventos_auditoria
            WHERE operacion = 'sincronizacion.oracle' AND resultado = 'exito'
            """
        )
    ).one()
    assert evento.despues["conteos"]["socios_insertados"] == 1

    lector.instantanea.socios[0]["saldo_ahorros"] = 220
    segunda = admin.post("/api/sincronizacion/oracle")
    assert segunda.status_code == 200, segunda.text
    assert segunda.json()["conteos"]["socios_insertados"] == 0
    assert segunda.json()["conteos"]["socios_actualizados"] == 1
    assert db.execute(text("SELECT count(*) FROM coac_socios")).scalar() == 1
    oracle_mapa = db.execute(
        text("SELECT count(*) FROM ubicaciones WHERE atributos_socio->>'origen' = 'oracle'")
    ).scalar()
    assert oracle_mapa == 1
    saldo = db.execute(text("SELECT saldo_ahorros FROM coac_socios WHERE numero_socio = 'SOC-000001'")).scalar()
    assert float(saldo) == 220
    vigentes = db.execute(
        text("SELECT count(*) FROM lotes_importacion WHERE formato = 'oracle' AND estado = 'completado'")
    ).scalar()
    retirados = db.execute(
        text("SELECT count(*) FROM lotes_importacion WHERE formato = 'oracle' AND estado = 'retirado'")
    ).scalar()
    assert vigentes == 1
    assert retirados == 1

    detalle = admin.get(f"/api/sincronizacion/oracle/{lote_id}")
    assert detalle.status_code == 200
    assert detalle.json()["id"] == lote_id
    historial = admin.get("/api/sincronizacion/oracle").json()["historial"]
    assert len(historial) == 2


def test_importacion_csv_sigue_funcionando_despues_de_oracle(admin: TestClient) -> None:
    fijar_lector(LectorMemoria())
    assert admin.post("/api/sincronizacion/oracle").status_code == 200
    csv = (
        "identificador_socio,nombre,latitud,longitud,provincia,canton,agencia,fecha\n"
        "SOC-CSV-1,Ana Pérez,-3.99313,-79.20422,Loja,Loja,Agencia Centro,2024-03-15\n"
    )
    carga = admin.post("/api/importaciones", files={"archivo": ("socios.csv", csv.encode(), "text/csv")})
    assert carga.status_code == 200, carga.text
    assert carga.json()["formato"] == "csv"
    publicado = admin.post(f"/api/importaciones/{carga.json()['id']}/publicar")
    assert publicado.status_code == 200, publicado.text
    assert publicado.json()["estado_codigo"] == "completado"
