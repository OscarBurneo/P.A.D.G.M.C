"""Alta de un potencial socio desde la ficha.

Reutiliza la clasificación del contrato de columnas. No hay geometría de
cantón en el proyecto: el punto se contrasta con el polígono provincial, que
es la regla `provincia_no_coincide` de la importación. La actividad económica
sale de los valores de la columna `agencia`, que es la lista de negocio que
el contrato ya maneja.
"""

import re
import uuid
from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.cedula import MENSAJE_CEDULA, cedula_valida
from app.errores import ErrorAplicacion
from app.modelos import Usuario
from app.modulos.auditoria.servicio import registrar as auditar
from app.modulos.cobertura.datos import normalizar
from app.modulos.importaciones.contrato import COLUMNAS
from app.modulos.ubicaciones.servicio import registrar as registrar_ubicacion

_LIMITE_NOMBRE = 60
_LIMITE_BARRIO = 80
_CORREO = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MENSAJE_CORREO = "El correo no tiene un formato válido."
_NOTA_TERRITORIO = "No hay geometría de cantón. El punto se valida contra el polígono de la provincia declarada."


def provincia_en(db: Session, latitud: float, longitud: float) -> dict:
    fila = db.execute(
        text(
            """
            SELECT nombre_clave, nombre
            FROM limites_provinciales
            WHERE ST_Intersects(
                geometria,
                ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)
            )
            ORDER BY ST_Area(geometria::geography) ASC
            LIMIT 1
            """
        ),
        {"lon": longitud, "lat": latitud},
    ).first()
    if fila is None:
        return {"provincia": None}
    return {"provincia": {"codigo": fila.nombre_clave, "nombre": fila.nombre}}


def catalogo(db: Session) -> dict:
    return {
        "identificador": _nuevo_identificador(),
        "actividades": _actividades(db),
        "provincias": _provincias(db),
        "cantones": _cantones(db),
        "nota_territorio": _NOTA_TERRITORIO,
        "nota_actividad": ("La actividad económica usa los valores de la columna agencia del contrato de columnas."),
    }


def recientes(db: Session, texto: str = "") -> dict:
    filtros = [
        "(l.estado = 'completado' OR u.lote_id IS NULL)",
        "COALESCE(u.atributos_socio->>'clasificacion', 'aceptada') = 'aceptada'",
    ]
    params: dict = {"limite": 20}
    if texto.strip():
        filtros.append(
            "("
            "u.atributos_socio->>'nombre' ILIKE :texto OR "
            "u.atributos_socio->>'identificador_socio' ILIKE :texto OR "
            "coalesce(u.cedula, '') ILIKE :texto OR "
            "coalesce(u.correo, '') ILIKE :texto OR "
            "u.atributos_socio->>'barrio' ILIKE :texto OR "
            "u.atributos_socio->>'canton' ILIKE :texto OR "
            "u.atributos_socio->>'provincia' ILIKE :texto OR "
            "u.atributos_socio->>'actividad_economica' ILIKE :texto OR "
            "u.atributos_socio->>'agencia' ILIKE :texto"
            ")"
        )
        params["texto"] = f"%{texto.strip()}%"
    donde = " AND ".join(filtros)
    filas = db.execute(
        text(
            f"""
            SELECT
                u.id::text AS id,
                u.lote_id IS NULL AS manual,
                btrim(coalesce(u.atributos_socio->>'identificador_socio', '')) AS identificador,
                btrim(coalesce(u.atributos_socio->>'nombre', '')) AS nombre,
                btrim(coalesce(
                    u.atributos_socio->>'actividad_economica',
                    u.atributos_socio->>'agencia',
                    ''
                )) AS actividad,
                btrim(coalesce(u.atributos_socio->>'provincia', '')) AS provincia,
                btrim(coalesce(u.atributos_socio->>'canton', '')) AS canton,
                btrim(coalesce(u.atributos_socio->>'barrio', '')) AS barrio,
                btrim(coalesce(u.cedula, '')) AS cedula,
                btrim(coalesce(u.correo, '')) AS correo,
                btrim(coalesce(u.atributos_socio->>'fecha', '')) AS fecha,
                ST_X(u.geom) AS longitud,
                ST_Y(u.geom) AS latitud
            FROM ubicaciones u
            LEFT JOIN lotes_importacion l ON l.id = u.lote_id
            WHERE {donde}
            ORDER BY u.creado_en DESC, u.id
            LIMIT :limite
            """
        ),
        params,
    ).all()
    return {
        "registros": [
            {
                "id": fila.id,
                "manual": bool(fila.manual),
                "identificador": fila.identificador,
                "nombre": fila.nombre,
                "actividad_economica": fila.actividad,
                "provincia": fila.provincia,
                "canton": fila.canton,
                "barrio": fila.barrio,
                "cedula": fila.cedula,
                "correo": fila.correo,
                "fecha": fila.fecha,
                "longitud": float(fila.longitud),
                "latitud": float(fila.latitud),
            }
            for fila in filas
        ],
        "nota_territorio": _NOTA_TERRITORIO,
    }


def guardar(db: Session, actor: Usuario, datos: dict) -> dict:
    errores = _errores_de_ficha(db, datos)
    if errores:
        _rechazar(db, actor, errores)
    identificador = str(datos.get("identificador") or "").strip() or _nuevo_identificador()
    actividad = str(datos.get("actividad_economica") or "").strip()
    barrio = " ".join(str(datos.get("barrio") or "").split())
    cedula = str(datos.get("cedula") or "").strip()
    correo = str(datos.get("correo") or "").strip().casefold()
    resultado = registrar_ubicacion(
        db,
        actor,
        {
            "identificador_socio": identificador,
            "nombre": datos.get("nombre"),
            "latitud": datos.get("latitud"),
            "longitud": datos.get("longitud"),
            "provincia": datos.get("provincia"),
            "canton": datos.get("canton"),
            "agencia": actividad,
            "fecha": date.today().isoformat(),
        },
        extras={"barrio": barrio, "actividad_economica": actividad, "cedula": cedula, "correo": correo},
    )
    db.execute(
        text(
            """
            UPDATE ubicaciones
            SET cedula = :cedula, correo = :correo
            WHERE id = CAST(:id AS uuid)
            """
        ),
        {"id": resultado["id"], "cedula": cedula, "correo": correo},
    )
    db.commit()
    ubicacion = resultado.get("ubicacion")
    if isinstance(ubicacion, dict):
        ubicacion["cedula"] = cedula
        ubicacion["correo"] = correo
    return resultado


def eliminar(db: Session, actor: Usuario, ubicacion_id: uuid.UUID) -> None:
    fila = db.execute(
        text(
            """
            SELECT
                u.id::text AS id,
                u.lote_id IS NULL AS manual,
                u.atributos_socio->>'identificador_clave' AS identificador_clave
            FROM ubicaciones u
            WHERE u.id = :id
            """
        ),
        {"id": ubicacion_id},
    ).first()
    if fila is None:
        raise ErrorAplicacion(404, "No hay un registro con ese identificador.", "registro_inexistente")
    if not fila.manual:
        raise ErrorAplicacion(
            409,
            "Este registro pertenece a un lote importado. Retírelo desde el lote.",
            "registro_de_lote",
        )
    auditar(
        db,
        actor_tipo="usuario",
        actor_id=actor.id,
        actor_etiqueta=actor.identificador,
        operacion="ubicacion.eliminar",
        entidad_tipo="ubicacion",
        entidad_id=fila.id,
        resultado="exito",
        antes={"identificador_clave": fila.identificador_clave},
        mensaje="Baja de un potencial socio registrado desde la ficha.",
    )
    db.execute(text("DELETE FROM ubicaciones WHERE id = :id"), {"id": ubicacion_id})
    db.commit()


def _rechazar(db: Session, actor: Usuario, errores: list[dict[str, str]]) -> None:
    auditar(
        db,
        actor_tipo="usuario",
        actor_id=actor.id,
        actor_etiqueta=actor.identificador,
        operacion="ubicacion.registrar",
        entidad_tipo="ubicacion",
        resultado="fallo",
        codigo_error="ubicacion_invalida",
        despues={"reglas": [error["regla"] for error in errores]},
        mensaje="La ficha no se guardó porque no pasó la validación.",
    )
    db.commit()
    raise ErrorAplicacion(
        422,
        "La ficha no se guardó. Corrija los campos indicados.",
        "ubicacion_invalida",
        errores=errores,
    )


def _errores_de_ficha(db: Session, datos: dict) -> list[dict[str, str]]:
    errores: list[dict[str, str]] = []
    cedula = str(datos.get("cedula") or "").strip()
    if not cedula_valida(cedula):
        errores.append(
            _error(
                "cedula",
                "cedula_invalida",
                MENSAJE_CEDULA,
                "Revise los 10 dígitos y el dígito verificador.",
            )
        )
    correo = str(datos.get("correo") or "").strip()
    if not _CORREO.fullmatch(correo):
        errores.append(
            _error("correo", "correo_invalido", MENSAJE_CORREO, "Escriba un correo con el formato nombre@dominio.")
        )
    nombre = " ".join(str(datos.get("nombre") or "").split())
    if len(nombre) > _LIMITE_NOMBRE:
        errores.append(
            _error(
                "nombre",
                "longitud_nombre",
                f"El nombre admite como máximo {_LIMITE_NOMBRE} caracteres.",
                "Acorte el nombre.",
            )
        )
    barrio = str(datos.get("barrio") or "")
    if not barrio.strip():
        errores.append(
            _error("barrio", "obligatorio_barrio", "El barrio es obligatorio.", "Escriba el barrio. Es texto libre.")
        )
    elif barrio.lstrip().startswith("="):
        errores.append(
            _error(
                "barrio",
                "formato_formula",
                "El barrio empieza por = y se trata como fórmula.",
                "Quite el signo =.",
            )
        )
    elif len(" ".join(barrio.split())) > _LIMITE_BARRIO:
        errores.append(
            _error(
                "barrio",
                "longitud_barrio",
                f"El barrio admite como máximo {_LIMITE_BARRIO} caracteres.",
                "Acorte el barrio.",
            )
        )
    actividad = str(datos.get("actividad_economica") or "").strip()
    if actividad not in set(_actividades(db)):
        errores.append(
            _error(
                "actividad_economica",
                "actividad_no_catalogada",
                "Elija una actividad económica de la lista.",
                "La lista sale de la columna agencia del contrato.",
            )
        )
    provincia = str(datos.get("provincia") or "").strip()
    canton = str(datos.get("canton") or "").strip()
    pares = {(normalizar(par["provincia"]), normalizar(par["canton"])) for par in _cantones(db)}
    if provincia and canton and (normalizar(provincia), normalizar(canton)) not in pares:
        errores.append(
            _error(
                "canton",
                "canton_no_catalogado",
                "El cantón no está en el catálogo de la provincia elegida.",
                "Elija un cantón de la lista de esa provincia.",
            )
        )
    return errores


def _error(campo: str, regla: str, mensaje: str, accion: str) -> dict[str, str]:
    return {"campo": campo, "regla": regla, "mensaje": mensaje, "accion": accion}


def _nuevo_identificador() -> str:
    return f"PS-{uuid.uuid4().hex[:8].upper()}"


def _actividades(db: Session) -> list[str]:
    ejemplo = next(columna.ejemplo for columna in COLUMNAS if columna.campo == "agencia")
    filas = db.execute(
        text(
            """
            SELECT DISTINCT btrim(u.atributos_socio->>'agencia') AS valor
            FROM ubicaciones u
            LEFT JOIN lotes_importacion l ON l.id = u.lote_id
            WHERE (l.estado = 'completado' OR u.lote_id IS NULL)
              AND COALESCE(u.atributos_socio->>'clasificacion', 'aceptada') = 'aceptada'
              AND btrim(coalesce(u.atributos_socio->>'agencia', '')) <> ''
            """
        )
    ).all()
    valores = {ejemplo, *(fila.valor for fila in filas if fila.valor)}
    return sorted(valores, key=str.casefold)


def _provincias(db: Session) -> list[dict[str, str]]:
    filas = db.execute(text("SELECT nombre_clave, nombre FROM limites_provinciales ORDER BY nombre")).all()
    return [{"codigo": fila.nombre_clave, "nombre": fila.nombre} for fila in filas]


def _cantones(db: Session) -> list[dict[str, str]]:
    pares = {(normalizar("Loja"), "Loja"): {"provincia": "Loja", "canton": "Loja"}}
    filas = db.execute(
        text(
            """
            SELECT DISTINCT
                btrim(u.atributos_socio->>'provincia') AS provincia,
                btrim(u.atributos_socio->>'canton') AS canton
            FROM ubicaciones u
            LEFT JOIN lotes_importacion l ON l.id = u.lote_id
            WHERE (l.estado = 'completado' OR u.lote_id IS NULL)
              AND COALESCE(u.atributos_socio->>'clasificacion', 'aceptada') = 'aceptada'
              AND btrim(coalesce(u.atributos_socio->>'provincia', '')) <> ''
              AND btrim(coalesce(u.atributos_socio->>'canton', '')) <> ''
            """
        )
    ).all()
    for fila in filas:
        pares[(normalizar(fila.provincia), normalizar(fila.canton))] = {
            "provincia": fila.provincia,
            "canton": fila.canton,
        }
    return sorted(pares.values(), key=lambda par: (par["provincia"].casefold(), par["canton"].casefold()))
