"""Lector de solo lectura de las cuatro vistas de COAC_CORE.

Usa `oracledb` en modo thin, sin Instant Client. El arranque de la API no
abre esta conexión: solo se consulta cuando alguien pide sincronizar.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol

from app.configuracion import ajustes
from app.errores import ErrorAplicacion

VISTAS = (
    "V_SOCIOS_CAPTACIONES",
    "V_CARTERA_CREDITO",
    "V_SUCURSALES",
    "V_VISITAS_CAMPO",
)

MENSAJE_NO_CONFIGURADO = (
    "Oracle no está configurado. Defina ORACLE_DSN, COAC_LECTURA y COAC_LECTURA_PASSWORD "
    "para leer las vistas de COAC_CORE."
)
MENSAJE_NO_DISPONIBLE = (
    "Oracle no responde o rechazó la conexión de solo lectura. "
    "Compruebe que el perfil oracle esté en marcha y que COAC_LECTURA pueda consultar las vistas."
)
MENSAJE_LECTURA = "No se pudieron leer las vistas de solo lectura de COAC_CORE."


class ErrorOracle(ErrorAplicacion):
    """Fallo controlado del conector. No tumba el arranque de la API."""


@dataclass
class InstantaneaCoac:
    socios: list[dict] = field(default_factory=list)
    cartera: list[dict] = field(default_factory=list)
    sucursales: list[dict] = field(default_factory=list)
    visitas: list[dict] = field(default_factory=list)

    def conteos(self) -> dict[str, int]:
        return {
            "socios": len(self.socios),
            "cartera": len(self.cartera),
            "sucursales": len(self.sucursales),
            "visitas": len(self.visitas),
        }


class LectorVistas(Protocol):
    def leer(self) -> InstantaneaCoac: ...


_lector_inyectado: LectorVistas | None = None


def fijar_lector(lector: LectorVistas | None) -> None:
    """Sustituye el lector real. Las pruebas inyectan un doble en memoria."""

    global _lector_inyectado
    _lector_inyectado = lector


def obtener_lector() -> LectorVistas:
    if _lector_inyectado is not None:
        return _lector_inyectado
    return LectorOracleThin()


def oracle_configurado() -> bool:
    if _lector_inyectado is not None:
        return True
    return ajustes.oracle_configurado


class LectorOracleThin:
    """Consulta SELECT sobre las vistas. No escribe en Oracle."""

    def leer(self) -> InstantaneaCoac:
        if not ajustes.oracle_configurado:
            raise ErrorOracle(503, MENSAJE_NO_CONFIGURADO, "oracle_no_configurado")
        try:
            import oracledb
        except ImportError as exc:
            raise ErrorOracle(
                503,
                "Falta el paquete oracledb. Instale las dependencias de la API para leer Oracle en modo thin.",
                "oracle_sin_driver",
            ) from exc
        conexion = None
        try:
            conexion = oracledb.connect(
                user=ajustes.oracle_usuario_lectura,
                password=ajustes.oracle_clave_lectura,
                dsn=ajustes.oracle_dsn.strip(),
                tcp_connect_timeout=ajustes.oracle_timeout_segundos,
            )
            return InstantaneaCoac(
                socios=_consultar(conexion, "V_SOCIOS_CAPTACIONES"),
                cartera=_consultar(conexion, "V_CARTERA_CREDITO"),
                sucursales=_consultar(conexion, "V_SUCURSALES"),
                visitas=_consultar(conexion, "V_VISITAS_CAMPO"),
            )
        except ErrorOracle:
            raise
        except Exception as exc:
            raise ErrorOracle(503, MENSAJE_NO_DISPONIBLE, "oracle_no_disponible") from exc
        finally:
            if conexion is not None:
                conexion.close()


def _consultar(conexion: object, vista: str) -> list[dict]:
    if vista not in VISTAS:
        raise ErrorOracle(500, MENSAJE_LECTURA, "oracle_vista_desconocida")
    cursor = conexion.cursor()
    try:
        cursor.execute(f"SELECT * FROM COAC_CORE.{vista}")
        columnas = [str(item[0]).casefold() for item in cursor.description]
        filas = []
        for cruda in cursor:
            filas.append({columnas[i]: _simple(cruda[i]) for i in range(len(columnas))})
        return filas
    except ErrorOracle:
        raise
    except Exception as exc:
        raise ErrorOracle(503, MENSAJE_LECTURA, "oracle_lectura_fallida") from exc
    finally:
        cursor.close()


def _simple(valor: object) -> object:
    if valor is None:
        return None
    if isinstance(valor, datetime):
        return valor.date().isoformat()
    if isinstance(valor, date):
        return valor.isoformat()
    if isinstance(valor, Decimal):
        return float(valor)
    if isinstance(valor, bytes):
        return valor.decode("utf-8", errors="replace")
    return valor
