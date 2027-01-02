"""HU-88: KPI prioritarios de Negocios y visitas de campo en el Dashboard."""

from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modulos.dashboard.indicadores import indicadores
from app.modulos.mapas.capas import par_30
from app.modulos.mapas.filtros import Seleccion
from app.modulos.sincronizacion.conector import InstantaneaCoac, fijar_lector
from tests.test_hu85_sincronizacion import CARTERA, SOCIO, SUCURSAL, VISITA, LectorMemoria
from tests.test_importaciones import _cargar, _csv, _fila


def setup_function() -> None:
    fijar_lector(None)


def teardown_function() -> None:
    fijar_lector(None)


def _socio(numero: str, zona: str, parroquia: str, **extra) -> dict:
    fila = dict(SOCIO)
    fila.update(
        {
            "numero_socio": numero,
            "codigo_zona": zona,
            "parroquia": parroquia,
            "latitud_centroide": extra.pop("latitud_centroide", -3.99313),
            "longitud_centroide": extra.pop("longitud_centroide", -79.20422),
        }
    )
    fila.update(extra)
    return fila


def _credito(
    identificador: str,
    numero: str,
    zona: str,
    parroquia: str,
    cartera: float,
    vencido: float,
    ndi: float,
    tipo: str = "Consumo",
    fecha: str = "2025-12-31",
    sucursal: str = "SUC-01",
    canton: str = "Loja",
) -> dict:
    fila = dict(CARTERA)
    fila.update(
        {
            "id_credito": identificador,
            "numero_socio": numero,
            "codigo_zona": zona,
            "canton": canton,
            "parroquia": parroquia,
            "saldo_cartera": cartera,
            "saldo_vencido": vencido,
            "saldo_ndi": ndi,
            "tipo_credito": tipo,
            "fecha_corte": fecha,
            "csucursal": sucursal,
        }
    )
    return fila


def _sucursal(
    codigo: str,
    zona: str,
    parroquia: str,
    nombre: str,
    latitud: float,
    longitud: float,
    canton: str = "Loja",
) -> dict:
    fila = dict(SUCURSAL)
    fila.update(
        {
            "csucursal": codigo,
            "codigo_zona": zona,
            "canton": canton,
            "parroquia": parroquia,
            "nombre_agencia": nombre,
            "latitud": latitud,
            "longitud": longitud,
            "latitud_centroide": latitud,
            "longitud_centroide": longitud,
        }
    )
    return fila


def _visita(
    identificador: str,
    numero: str,
    zona: str,
    parroquia: str,
    resultado: str,
    monto: float,
    fecha: str,
    sucursal: str = "SUC-01",
    canton: str = "Loja",
) -> dict:
    fila = dict(VISITA)
    fila.update(
        {
            "id_visita": identificador,
            "numero_socio": numero,
            "codigo_zona": zona,
            "canton": canton,
            "parroquia": parroquia,
            "resultado": resultado,
            "monto_colocado": monto,
            "fecha_visita": fecha,
            "csucursal": sucursal,
        }
    )
    return fila


def _sincronizar(admin: TestClient, *, capacitacion: bool = True) -> None:
    socios = [
        _socio(
            "SOC-000001",
            "Z-LOJA-01",
            "El Sagrario",
            genero="F",
            recibio_capacitacion="S" if capacitacion else None,
            saldo_ahorros=100,
            monto_dpf=50,
            tiene_credito_vigente="S",
        ),
        _socio(
            "SOC-000002",
            "Z-LOJA-01",
            "El Sagrario",
            genero="F",
            recibio_capacitacion="N" if capacitacion else None,
            saldo_ahorros=20,
            monto_dpf=0,
            tiene_credito_vigente="N",
            latitud=-3.99350,
            longitud=-79.20450,
        ),
        _socio(
            "SOC-000003",
            "Z-LOJA-01",
            "El Sagrario",
            genero="M",
            recibio_capacitacion="S" if capacitacion else None,
            saldo_ahorros=30,
            monto_dpf=10,
            tiene_credito_vigente="S",
            latitud=-3.99280,
            longitud=-79.20390,
        ),
        _socio(
            "SOC-000004",
            "Z-MACARA-01",
            "Macara",
            provincia="Loja",
            canton="Macara",
            genero="F",
            recibio_capacitacion="S" if capacitacion else None,
            saldo_ahorros=400,
            monto_dpf=200,
            tiene_credito_vigente="S",
            latitud=-4.38000,
            longitud=-79.95000,
            latitud_centroide=-4.38000,
            longitud_centroide=-79.95000,
        ),
    ]
    cartera = [
        _credito("CR-0001", "SOC-000001", "Z-LOJA-01", "El Sagrario", 1000, 80, 20, "Consumo"),
        _credito("CR-0002", "SOC-000003", "Z-LOJA-01", "El Sagrario", 500, 0, 0, "Microcrédito"),
        _credito(
            "CR-0003",
            "SOC-000004",
            "Z-MACARA-01",
            "Macara",
            2000,
            0,
            0,
            "Microcrédito",
            sucursal="SUC-02",
            canton="Macara",
        ),
    ]
    sucursales = [
        _sucursal("SUC-01", "Z-LOJA-01", "El Sagrario", "Agencia Centro", -3.99313, -79.20422),
        _sucursal("SUC-02", "Z-MACARA-01", "Macara", "Agencia Macara", -4.38000, -79.95000, canton="Macara"),
    ]
    visitas = [
        _visita("VI-0001", "SOC-000001", "Z-LOJA-01", "El Sagrario", "Colocación", 400, "2025-12-20"),
        _visita("VI-0002", "SOC-000002", "Z-LOJA-01", "El Sagrario", "No ubicado", 0, "2025-12-10"),
        _visita("VI-0003", "SOC-000003", "Z-LOJA-01", "El Sagrario", "Contactado", 0, "2025-11-02"),
        _visita(
            "VI-0004",
            "SOC-000004",
            "Z-MACARA-01",
            "Macara",
            "Seguimiento",
            0,
            "2025-12-01",
            sucursal="SUC-02",
            canton="Macara",
        ),
    ]
    fijar_lector(LectorMemoria(InstantaneaCoac(socios=socios, cartera=cartera, sucursales=sucursales, visitas=visitas)))
    respuesta = admin.post("/api/sincronizacion/oracle")
    assert respuesta.status_code == 200, respuesta.text


def test_par_30_reutiliza_la_formula_de_hu86() -> None:
    assert par_30(80, 20, 1500) == 6.67
    assert par_30(0, 0, 500) == 0.0
    assert par_30(10, 0, 0) is None


def test_indicadores_calcula_cada_kpi(admin: TestClient) -> None:
    _sincronizar(admin)
    respuesta = admin.get("/api/dashboard/indicadores")
    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    kpis = cuerpo["kpis"]
    assert kpis["par_30"]["valor"] == par_30(80, 20, 3500)
    assert kpis["par_30"]["sin_dato"] is False
    assert kpis["captaciones_ahorros"]["valor"] == 550
    assert kpis["captaciones_dpf"]["valor"] == 260
    assert kpis["cartera_total"]["valor"] == 3500
    assert kpis["microcredito"]["valor"] == 2500
    assert kpis["mujeres_con_credito"]["valor"] == 2
    assert kpis["mujeres_con_capacitacion"]["valor"] == 2
    assert kpis["cumplimiento_visitas"]["valor"] == 75.0
    assert kpis["conversion_visitas"]["valor"] == 25.0
    assert kpis["dias_ultima_visita"]["sin_dato"] is False
    assert kpis["dias_ultima_visita"]["valor"] >= 0
    assert cuerpo["series"]["par_30"]
    assert cuerpo["series"]["cumplimiento_visitas"]
    assert "PAR 30 = (Vencido + NDI) / Cartera Total" in cuerpo["definiciones"]["par_30"]


def test_kpi_sin_datos_es_sin_dato_y_no_cero(admin: TestClient) -> None:
    vacio = admin.get("/api/dashboard/indicadores")
    assert vacio.status_code == 200, vacio.text
    for clave, kpi in vacio.json()["kpis"].items():
        assert kpi["sin_dato"] is True, clave
        assert kpi["valor"] is None, clave
        assert kpi["etiqueta"] == "Sin dato", clave

    _sincronizar(admin)
    filtrado = admin.get("/api/dashboard/indicadores", params={"canton": "Zapotillo"})
    assert filtrado.status_code == 200, filtrado.text
    kpis = filtrado.json()["kpis"]
    assert kpis["par_30"]["valor"] is None
    assert kpis["par_30"]["etiqueta"] == "Sin dato"
    assert kpis["cartera_total"]["valor"] is None
    assert kpis["captaciones_ahorros"]["valor"] is None
    assert kpis["cumplimiento_visitas"]["valor"] is None


def test_par_30_cero_real_no_es_sin_dato(admin: TestClient) -> None:
    socios = [
        _socio("SOC-000001", "Z-LOJA-01", "El Sagrario", saldo_ahorros=0, monto_dpf=0, tiene_credito_vigente="S"),
    ]
    cartera = [_credito("CR-0001", "SOC-000001", "Z-LOJA-01", "El Sagrario", 500, 0, 0)]
    sucursales = [_sucursal("SUC-01", "Z-LOJA-01", "El Sagrario", "Agencia Centro", -3.99313, -79.20422)]
    visitas = [_visita("VI-0001", "SOC-000001", "Z-LOJA-01", "El Sagrario", "No ubicado", 0, "2025-12-20")]
    fijar_lector(LectorMemoria(InstantaneaCoac(socios=socios, cartera=cartera, sucursales=sucursales, visitas=visitas)))
    assert admin.post("/api/sincronizacion/oracle").status_code == 200
    kpis = admin.get("/api/dashboard/indicadores").json()["kpis"]
    assert kpis["par_30"]["valor"] == 0.0
    assert kpis["par_30"]["sin_dato"] is False
    assert kpis["captaciones_ahorros"]["valor"] == 0
    assert kpis["captaciones_ahorros"]["sin_dato"] is False
    assert kpis["microcredito"]["valor"] == 0
    assert kpis["microcredito"]["sin_dato"] is False
    assert kpis["conversion_visitas"]["valor"] == 0.0
    assert kpis["conversion_visitas"]["sin_dato"] is False
    assert kpis["cumplimiento_visitas"]["valor"] == 0.0


def test_capacitacion_ausente_es_sin_dato(admin: TestClient, db: Session) -> None:
    _sincronizar(admin, capacitacion=False)
    db.execute(text("UPDATE coac_socios SET recibio_capacitacion = NULL"))
    db.commit()
    kpis = admin.get("/api/dashboard/indicadores").json()["kpis"]
    assert kpis["mujeres_con_capacitacion"]["sin_dato"] is True
    assert kpis["mujeres_con_capacitacion"]["valor"] is None
    assert kpis["mujeres_con_capacitacion"]["etiqueta"] == "Sin dato"
    assert "capacitación" in (kpis["mujeres_con_capacitacion"]["motivo"] or "").casefold()
    assert kpis["mujeres_con_credito"]["sin_dato"] is False
    assert kpis["mujeres_con_credito"]["valor"] == 2


def test_filtros_del_mapa_recalculan_los_kpi(admin: TestClient) -> None:
    _sincronizar(admin)
    todos = admin.get("/api/dashboard/indicadores").json()["kpis"]
    canton = admin.get("/api/dashboard/indicadores", params={"canton": "Macara"}).json()
    assert canton["filtros_activos"]
    assert canton["kpis"]["cartera_total"]["valor"] == 2000
    assert canton["kpis"]["cartera_total"]["valor"] != todos["cartera_total"]["valor"]
    assert canton["kpis"]["captaciones_ahorros"]["valor"] == 400
    assert canton["kpis"]["microcredito"]["valor"] == 2000
    agencia = admin.get("/api/dashboard/indicadores", params={"agencia": "Agencia Centro"}).json()["kpis"]
    assert agencia["cartera_total"]["valor"] == 1500
    fecha = admin.get(
        "/api/dashboard/indicadores",
        params={"fecha_desde": "2025-12-01", "fecha_hasta": "2025-12-31"},
    ).json()["kpis"]
    assert fecha["cumplimiento_visitas"]["sin_dato"] is False
    assert fecha["conversion_visitas"]["valor"] == round(100.0 * 1 / 3, 2)


def test_indicadores_no_exponen_datos_personales(admin: TestClient) -> None:
    _sincronizar(admin)
    respuesta = admin.get("/api/dashboard/indicadores")
    assert respuesta.status_code == 200, respuesta.text
    texto = respuesta.text.casefold()
    assert "soc-000001" not in texto
    assert "cedula" not in texto
    assert "ruc" not in texto
    assert "numero_socio" not in texto
    assert "identificador_socio" not in texto
    assert "codigo_oficial" not in texto
    cuerpo = respuesta.json()
    for kpi in cuerpo["kpis"].values():
        assert "numero_socio" not in kpi
        assert "cedula" not in kpi


def test_dias_ultima_visita_usa_la_fecha_de_referencia(admin: TestClient, db: Session) -> None:
    _sincronizar(admin)
    cuerpo = indicadores(db, Seleccion(), hoy=date(2025, 12, 30))
    assert cuerpo["kpis"]["dias_ultima_visita"]["valor"] == 10
    assert cuerpo["kpis"]["dias_ultima_visita"]["sin_dato"] is False


def test_total_e_importacion_siguen_igual_tras_los_kpi(admin: TestClient) -> None:
    _sincronizar(admin)
    total = admin.get("/api/dashboard/mapa", params={"indicador": "total"})
    assert total.status_code == 200, total.text
    assert total.json()["indicador"] == "total"
    mora = admin.get("/api/dashboard/mapa", params={"indicador": "mora"})
    assert mora.status_code == 200
    assert mora.json()["sintetico"] is False
    lote = _cargar(admin, _csv([_fila("CSV-HU88", nombre="Ana Pérez")]))
    publicado = admin.post(f"/api/importaciones/{lote['id']}/publicar")
    assert publicado.status_code == 200, publicado.text
    calor = admin.get("/api/mapas/calor")
    assert calor.status_code == 200
    assert calor.json()["total_registros"] >= 1
    indicadores_despues = admin.get("/api/dashboard/indicadores").json()
    assert indicadores_despues["kpis"]["cartera_total"]["valor"] == 3500
