"""HU-86: capas reales de Mora (PAR 30) y Accesibilidad a crédito."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.modulos.mapas.capas import (
    componente_brecha,
    componente_captacion,
    componente_cobertura,
    indice_accesibilidad,
    par_30,
)
from app.modulos.sincronizacion.conector import InstantaneaCoac, fijar_lector
from tests.test_hu85_sincronizacion import CARTERA, SOCIO, SUCURSAL, VISITA, LectorMemoria
from tests.test_importaciones import _cargar, _csv, _fila


def setup_function() -> None:
    fijar_lector(None)


def teardown_function() -> None:
    fijar_lector(None)


def test_par_30_cartera_cero_o_ausente_es_nulo() -> None:
    assert par_30(80, 20, 1000) == 10.0
    assert par_30(0, 0, 500) == 0.0
    assert par_30(10, 0, 0) is None
    assert par_30(10, 5, None) is None
    assert par_30(0, 0, 0) is None


def test_accesibilidad_promedia_los_tres_componentes() -> None:
    captacion = componente_captacion(2, 4)
    brecha = componente_brecha(4, 100)
    cobertura = componente_cobertura(0)
    assert captacion == 0.5
    assert brecha == 0.96
    assert cobertura == 0.0
    assert indice_accesibilidad(captacion, brecha, cobertura) == 48.67
    assert componente_captacion(1, 0) is None
    assert componente_brecha(3, 0) is None
    assert componente_cobertura(None) is None
    assert indice_accesibilidad(0.5, 0.96, None) is None
    assert componente_cobertura(30) == 1.0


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
) -> dict:
    fila = dict(CARTERA)
    fila.update(
        {
            "id_credito": identificador,
            "numero_socio": numero,
            "codigo_zona": zona,
            "parroquia": parroquia,
            "saldo_cartera": cartera,
            "saldo_vencido": vencido,
            "saldo_ndi": ndi,
        }
    )
    return fila


def _sucursal(codigo: str, zona: str, parroquia: str, latitud: float, longitud: float) -> dict:
    fila = dict(SUCURSAL)
    fila.update(
        {
            "csucursal": codigo,
            "codigo_zona": zona,
            "parroquia": parroquia,
            "latitud": latitud,
            "longitud": longitud,
            "latitud_centroide": latitud,
            "longitud_centroide": longitud,
        }
    )
    return fila


def _sincronizar(admin: TestClient) -> None:
    socios = [
        _socio(
            "SOC-000001",
            "Z-LOJA-01",
            "El Sagrario",
            tiene_ahorro_activo="S",
            tiene_credito_vigente="S",
            poblacion_inec=100,
        ),
        _socio(
            "SOC-000002",
            "Z-LOJA-01",
            "El Sagrario",
            tiene_ahorro_activo="S",
            tiene_dpf_activo="N",
            tiene_credito_vigente="N",
            poblacion_inec=100,
            latitud=-3.99350,
            longitud=-79.20450,
        ),
        _socio(
            "SOC-000003",
            "Z-LOJA-01",
            "El Sagrario",
            tiene_ahorro_activo="N",
            tiene_dpf_activo="S",
            tiene_credito_vigente="N",
            poblacion_inec=100,
            latitud=-3.99280,
            longitud=-79.20390,
        ),
        _socio(
            "SOC-000004",
            "Z-LOJA-01",
            "El Sagrario",
            tiene_ahorro_activo="N",
            tiene_dpf_activo="N",
            tiene_credito_vigente="N",
            poblacion_inec=100,
            latitud=-3.99400,
            longitud=-79.20500,
        ),
        _socio(
            "SOC-000005",
            "Z-LOJA-02",
            "San Sebastian",
            tiene_ahorro_activo="S",
            tiene_credito_vigente="S",
            poblacion_inec=80,
            latitud=-3.98000,
            longitud=-79.19000,
            latitud_centroide=-3.98000,
            longitud_centroide=-79.19000,
        ),
        _socio(
            "SOC-000006",
            "Z-LOJA-03",
            "El Valle",
            tiene_ahorro_activo="S",
            tiene_credito_vigente="N",
            poblacion_inec=50,
            latitud=-4.01000,
            longitud=-79.22000,
            latitud_centroide=-4.01000,
            longitud_centroide=-79.22000,
        ),
        _socio(
            "SOC-000007",
            "Z-LOJA-04",
            "Sucre",
            tiene_ahorro_activo="S",
            tiene_credito_vigente="S",
            poblacion_inec=40,
            latitud=-3.97000,
            longitud=-79.21000,
            latitud_centroide=-3.97000,
            longitud_centroide=-79.21000,
        ),
    ]
    cartera = [
        _credito("CR-0001", "SOC-000001", "Z-LOJA-01", "El Sagrario", 1000, 80, 20),
        _credito("CR-0002", "SOC-000005", "Z-LOJA-02", "San Sebastian", 0, 0, 0),
        _credito("CR-0003", "SOC-000007", "Z-LOJA-04", "Sucre", 500, 0, 0),
    ]
    sucursales = [
        _sucursal("SUC-01", "Z-LOJA-01", "El Sagrario", -3.99313, -79.20422),
        _sucursal("SUC-02", "Z-LOJA-02", "San Sebastian", -3.98000, -79.19000),
        _sucursal("SUC-03", "Z-LOJA-03", "El Valle", -4.01000, -79.22000),
        _sucursal("SUC-04", "Z-LOJA-04", "Sucre", -3.97000, -79.21000),
    ]
    visitas = [dict(VISITA)]
    fijar_lector(LectorMemoria(InstantaneaCoac(socios=socios, cartera=cartera, sucursales=sucursales, visitas=visitas)))
    respuesta = admin.post("/api/sincronizacion/oracle")
    assert respuesta.status_code == 200, respuesta.text


def _zona(cuerpo: dict, codigo: str) -> dict:
    return next(item for item in cuerpo["zonas"] if item["codigo_zona"] == codigo)


def test_capa_mora_par_30_y_sin_dato(admin: TestClient) -> None:
    _sincronizar(admin)
    mora = admin.get("/api/dashboard/mapa", params={"indicador": "mora"})
    assert mora.status_code == 200, mora.text
    cuerpo = mora.json()
    assert cuerpo["sintetico"] is False
    assert cuerpo["regla"] == "PAR 30 = (Vencido + NDI) / Cartera Total"
    assert cuerpo["leyenda"]["variable"] == "Mora (PAR 30)"
    assert "Sin dato" in cuerpo["leyenda"]["sin_dato"]
    sagrario = _zona(cuerpo, "Z-LOJA-01")
    assert sagrario["par_30"] == 10.0
    assert sagrario["sin_dato"] is False
    assert sagrario["etiqueta"] == "10.00 %"
    sebastian = _zona(cuerpo, "Z-LOJA-02")
    assert sebastian["saldo_cartera"] == 0
    assert sebastian["par_30"] is None
    assert sebastian["valor"] is None
    assert sebastian["sin_dato"] is True
    assert sebastian["etiqueta"] == "Sin dato"
    valle = _zona(cuerpo, "Z-LOJA-03")
    assert valle["creditos"] == 0
    assert valle["par_30"] is None
    assert valle["sin_dato"] is True
    sucre = _zona(cuerpo, "Z-LOJA-04")
    assert sucre["par_30"] == 0.0
    assert sucre["sin_dato"] is False
    celda_sin_dato = next(celda for celda in cuerpo["celdas"] if celda["codigo_zona"] == "Z-LOJA-02")
    assert celda_sin_dato["sin_dato"] is True
    assert celda_sin_dato["valor"] is None
    assert celda_sin_dato["etiqueta"] == "Sin dato"


def test_capa_acceso_usa_los_tres_componentes(admin: TestClient) -> None:
    _sincronizar(admin)
    acceso = admin.get("/api/dashboard/mapa", params={"indicador": "acceso"})
    assert acceso.status_code == 200, acceso.text
    cuerpo = acceso.json()
    assert cuerpo["sintetico"] is False
    assert cuerpo["leyenda"]["variable"] == "Accesibilidad a crédito"
    assert cuerpo["leyenda"]["unidad"] == "índice de 0 a 100"
    sagrario = _zona(cuerpo, "Z-LOJA-01")
    assert sagrario["socios"] == 4
    assert sagrario["socios_captacion_sin_credito"] == 2
    assert sagrario["poblacion_inec"] == 100
    assert sagrario["componente_captacion"] == 0.5
    assert sagrario["componente_brecha"] == 0.96
    assert sagrario["componente_cobertura"] is not None
    assert sagrario["distancia_km"] is not None
    esperado = indice_accesibilidad(
        sagrario["componente_captacion"],
        sagrario["componente_brecha"],
        sagrario["componente_cobertura"],
    )
    assert sagrario["indice_accesibilidad"] == esperado
    assert sagrario["sin_dato"] is False
    assert 0 <= sagrario["valor"] <= 100


def test_capa_agregada_no_expone_datos_personales(admin: TestClient) -> None:
    _sincronizar(admin)
    for indicador in ("mora", "acceso"):
        respuesta = admin.get("/api/dashboard/mapa", params={"indicador": indicador})
        assert respuesta.status_code == 200, respuesta.text
        texto = respuesta.text.casefold()
        assert "soc-000001" not in texto
        assert "cedula" not in texto
        assert "ruc" not in texto
        assert "numero_socio" not in texto
        assert "identificador_socio" not in texto
        cuerpo = respuesta.json()
        for zona in cuerpo["zonas"]:
            assert "numero_socio" not in zona
            assert "cedula" not in zona
            assert "ruc" not in zona


def test_total_e_importacion_siguen_igual_tras_las_capas(admin: TestClient) -> None:
    _sincronizar(admin)
    total = admin.get("/api/dashboard/mapa", params={"indicador": "total"})
    assert total.status_code == 200, total.text
    assert total.json()["sintetico"] is False
    assert total.json()["indicador"] == "total"
    calor = admin.get("/api/mapas/calor")
    assert calor.status_code == 200
    assert calor.json()["total_registros"] >= 1
    lote = _cargar(admin, _csv([_fila("CSV-HU86", nombre="Ana Pérez")]))
    publicado = admin.post(f"/api/importaciones/{lote['id']}/publicar")
    assert publicado.status_code == 200, publicado.text
    calor_despues = admin.get("/api/mapas/calor").json()
    assert calor_despues["total_registros"] >= calor.json()["total_registros"]
    mora = admin.get("/api/dashboard/mapa", params={"indicador": "mora"}).json()
    assert mora["sintetico"] is False
    assert _zona(mora, "Z-LOJA-01")["par_30"] == 10.0
