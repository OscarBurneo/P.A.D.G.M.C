"""Cédula ecuatoriana: módulo 10, provincia y tercer dígito."""

import pytest
from fastapi.testclient import TestClient

from app.cedula import cedula_valida
from tests.test_ficha_socio import _cuerpo


@pytest.mark.parametrize(
    ("cedula", "valida"),
    [
        ("1712345675", True),
        ("3012345678", True),
        ("1712345676", False),
        ("9912345675", False),
        ("1762345675", False),
        ("171234567", False),
        ("171234567A", False),
        ("0012345675", False),
    ],
)
def test_modulo_10(cedula: str, valida: bool) -> None:
    assert cedula_valida(cedula) is valida


def test_la_ficha_rechaza_cedula_y_correo_invalidos(admin: TestClient) -> None:
    identificador = admin.get("/api/socios/catalogo").json()["identificador"]
    for cedula in ("1712345676", "9912345675", "1762345675", "171234567", "171234567A"):
        respuesta = admin.post("/api/socios", json=_cuerpo(identificador, cedula=cedula))
        assert respuesta.status_code == 422, respuesta.text
        assert "cedula_invalida" in {error["regla"] for error in respuesta.json()["errores"]}
        assert "dígito verificador" in respuesta.text
    correo = admin.post("/api/socios", json=_cuerpo(identificador, correo="sin-arroba"))
    assert correo.status_code == 422, correo.text
    assert "correo_invalido" in {error["regla"] for error in correo.json()["errores"]}
