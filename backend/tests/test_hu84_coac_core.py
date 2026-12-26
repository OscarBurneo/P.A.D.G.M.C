"""HU-84: anonimización, determinismo, PAR 30, coordenadas y DDL de COAC_CORE."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from openpyxl import Workbook

RAIZ = Path(__file__).resolve().parents[2]
RUTA = RAIZ / "herramientas" / "cargar_dataset_coac.py"
SPEC = importlib.util.spec_from_file_location("cargar_dataset_coac", RUTA)
coac = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
sys.modules["cargar_dataset_coac"] = coac
SPEC.loader.exec_module(coac)

# Cédulas y RUC de prueba, con dígito verificador. No son de socios reales.
CEDULA_A = "1712345675"


def _cedula_con_verificador(base9: str) -> str:
    total = 0
    for digito, coeficiente in zip(base9, (2, 1, 2, 1, 2, 1, 2, 1, 2), strict=True):
        producto = int(digito) * coeficiente
        if producto > 9:
            producto -= 9
        total += producto
    return base9 + str((10 - (total % 10)) % 10)


CEDULA_B = _cedula_con_verificador("110456789")
RUC_A = "1712345675001"
RUC_B = CEDULA_B + "001"


def test_cedula_y_ruc_de_prueba_son_detectables() -> None:
    assert coac.cedula_valida(CEDULA_A)
    assert coac.cedula_valida(CEDULA_B)
    assert coac.ruc_valido(RUC_A)
    assert coac.ruc_valido(RUC_B)
    assert coac.parece_identificador_personal(CEDULA_A)
    assert not coac.parece_identificador_personal("SOC-000001")


def test_dataset_autocontenido_es_determinista_e_integro() -> None:
    primero = coac.generar_dataset(semilla=coac.SEMILLA, socios=80)
    segundo = coac.generar_dataset(semilla=coac.SEMILLA, socios=80)
    assert primero.como_dict() == segundo.como_dict()
    otro = coac.generar_dataset(semilla=coac.SEMILLA + 1, socios=80)
    assert primero.socios != otro.socios
    assert len(primero.socios) == 80
    assert {z["provincia"] for z in primero.zonas} == {"Loja", "El Oro", "Zamora Chinchipe"}
    assert len({(z["provincia"], z["canton"]) for z in primero.zonas}) == 39
    coac.verificar_dataset(primero)
    assert coac.buscar_pii(primero) == []
    assert all(s["numero_socio"].startswith("SOC-") for s in primero.socios)


def test_par_30_coordenadas_y_ddl() -> None:
    dataset = coac.generar_dataset(socios=120)
    indicador = coac.par_30(dataset.cartera)
    assert indicador is not None
    total = sum(c["saldo_cartera"] for c in dataset.cartera)
    riesgo = sum(c["saldo_vencido"] + c["saldo_ndi"] for c in dataset.cartera)
    assert abs(indicador - riesgo / total) < 1e-12
    assert 0 <= indicador <= 1
    provincias = coac.cargar_provincias()
    zonas = {z["codigo_zona"]: z for z in dataset.zonas}
    for socio in dataset.socios:
        zona = zonas[socio["codigo_zona"]]
        lat, lon = socio["latitud"], socio["longitud"]
        assert coac.ECUADOR_LAT[0] <= lat <= coac.ECUADOR_LAT[1]
        assert coac.ECUADOR_LON[0] <= lon <= coac.ECUADOR_LON[1]
        assert coac.INFLUENCIA_LAT[0] <= lat <= coac.INFLUENCIA_LAT[1]
        assert coac.INFLUENCIA_LON[0] <= lon <= coac.INFLUENCIA_LON[1]
        assert coac.punto_en_geometria(lon, lat, provincias[zona["provincia"]])
    for sucursal in dataset.sucursales:
        zona = zonas[sucursal["codigo_zona"]]
        assert coac.punto_en_geometria(sucursal["longitud"], sucursal["latitud"], provincias[zona["provincia"]])
    tablas = coac.DDL_TABLAS.read_text(encoding="utf-8")
    vistas = coac.DDL_VISTAS.read_text(encoding="utf-8")
    for tabla in coac.TABLAS:
        assert f"COAC_CORE.{tabla}" in tablas
    for vista in coac.VISTAS:
        assert f"COAC_CORE.{vista}" in vistas
        assert "CREATE OR REPLACE VIEW" in vistas
    assert "saldo_vencido + saldo_ndi <= saldo_cartera" in tablas


def test_modo_hibrido_anonimiza_excel(tmp_path: Path) -> None:
    ahorros = tmp_path / "ahorros.xlsx"
    dpf = tmp_path / "dpf.xlsx"
    libro = Workbook()
    hoja = libro.active
    hoja.append(["cedula", "nombre", "saldo", "estado", "agencia"])
    hoja.append([CEDULA_A, "Persona Uno", 120.5, "ACTIVA", "Agencia Loja"])
    hoja.append([CEDULA_B, "Persona Dos", 80, "ACTIVA", "Agencia Zamora"])
    hoja.append([RUC_A, "Negocio Uno", 300, "ACTIVA", "Agencia Machala"])
    libro.save(ahorros)
    libro_dpf = Workbook()
    hoja_dpf = libro_dpf.active
    hoja_dpf.append(["ruc", "nombres", "monto", "estado"])
    hoja_dpf.append([CEDULA_B, "Persona Dos", 1500, "VIGENTE"])
    libro_dpf.save(dpf)

    dataset = coac.generar_dataset(socios=3, ahorros=ahorros, dpf=dpf)
    assert dataset.modo == "hibrido"
    texto = str(dataset.como_dict())
    for prohibido in (CEDULA_A, CEDULA_B, RUC_A, "Persona Uno", "Persona Dos", "Negocio Uno"):
        assert prohibido not in texto
    assert coac.buscar_pii(dataset) == []
    assert all(s["numero_socio"].startswith("SOC-") for s in dataset.socios)
    assert dataset.cuentas
    assert dataset.dpf
    otra = coac.generar_dataset(socios=3, ahorros=ahorros, dpf=dpf)
    assert dataset.como_dict() == otra.como_dict()


def test_ninguna_cedula_ni_ruc_queda_en_exportacion(tmp_path: Path) -> None:
    dataset = coac.generar_dataset(socios=40)
    coac.exportar(dataset, tmp_path)
    for ruta in tmp_path.glob("*.csv"):
        contenido = ruta.read_text(encoding="utf-8")
        assert coac.extraer_identificadores(contenido) == []
    sql = (tmp_path / "carga_coac_core.sql").read_text(encoding="utf-8")
    assert "COAC_CORE.SOCIOS" in sql
    assert coac.extraer_identificadores(sql) == []
