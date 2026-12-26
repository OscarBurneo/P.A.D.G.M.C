"""Configuración leída del entorno. Los secretos no tienen valor por defecto usable."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

RAIZ = Path(__file__).resolve().parents[2]


class Ajustes(BaseSettings):
    """Parámetros de arranque.

    Hash, inactividad y protección de la última cuenta administradora son
    propuestas pendientes de aprobación (P-09).
    """

    model_config = SettingsConfigDict(
        env_file=str(RAIZ / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    entorno: str = "desarrollo"
    base_datos_url: str = "postgresql+psycopg://padgmc:cambiar-esto@localhost:5432/padgmc"
    sembrar_al_iniciar: bool = True

    admin_identificador: str = "admin"
    admin_nombre: str = "Administrador inicial"
    admin_correo: str = "admin@padgmc.example"
    admin_contrasena: str = "cambiar-esto"

    cookie_nombre: str = "padgmc_sesion"
    cookie_secure: bool = False
    cookie_samesite: str = "lax"
    confiar_proxy: bool = False
    cors_origenes: str = "http://localhost:5173,http://localhost:8080"

    sesion_inactividad_minutos: int = Field(default=30, ge=5, le=720)
    sesion_duracion_maxima_horas: int = Field(default=8, ge=1, le=72)
    contrasena_longitud_minima: int = Field(default=10, ge=8, le=128)
    proteger_ultima_cuenta_admin: bool = True
    nombre_producto: str = "GeoOportunidades"
    subtitulo_producto: str = "Inteligencia territorial"

    argon2_time_cost: int = Field(default=3, ge=1, le=10)
    argon2_memory_cost: int = Field(default=65536, ge=8192, le=1048576)
    argon2_parallelism: int = Field(default=2, ge=1, le=8)
    argon2_hash_len: int = Field(default=32, ge=16, le=64)
    argon2_salt_len: int = Field(default=16, ge=16, le=64)
    importaciones_directorio: str = ""

    # Oracle COAC_CORE, solo lectura (HU-85). Vacío: la API arranca igual.
    oracle_dsn: str = ""
    oracle_lectura_user: str = "COAC_LECTURA"
    coac_lectura: str = ""
    coac_lectura_password: str = ""
    oracle_timeout_segundos: int = Field(default=8, ge=1, le=60)

    @property
    def oracle_usuario_lectura(self) -> str:
        return (self.coac_lectura or self.oracle_lectura_user or "COAC_LECTURA").strip()

    @property
    def oracle_clave_lectura(self) -> str:
        return (self.coac_lectura_password or "").strip()

    @property
    def oracle_configurado(self) -> bool:
        return bool(self.oracle_dsn.strip() and self.oracle_usuario_lectura and self.oracle_clave_lectura)

    @property
    def cookie_es_segura(self) -> bool:
        if self.entorno == "produccion":
            return True
        return self.cookie_secure

    @property
    def origenes_cors(self) -> list[str]:
        return [origen.strip() for origen in self.cors_origenes.split(",") if origen.strip()]

    @property
    def directorio_importaciones(self) -> Path:
        if self.importaciones_directorio.strip():
            return Path(self.importaciones_directorio)
        return RAIZ / "var" / "importaciones"


@lru_cache
def obtener_ajustes() -> Ajustes:
    return Ajustes()


ajustes = obtener_ajustes()
