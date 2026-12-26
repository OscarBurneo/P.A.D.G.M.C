"""Avisos de procesos de importación que ya terminaron o fallaron."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.dependencias import exige, obtener_db
from app.modelos import Usuario

router = APIRouter(prefix="/api/avisos", tags=["avisos"])

_TEXTOS = {
    "completado": "terminó correctamente",
    "finalizado_con_errores": "terminó con errores",
    "cancelado": "se canceló",
}
_TITULOS = {
    "completado": "Importación terminada",
    "finalizado_con_errores": "Importación con errores",
    "cancelado": "Importación cancelada",
}
_TIPOS = {
    "completado": "exito",
    "finalizado_con_errores": "error",
    "cancelado": "aviso",
}


@router.get("")
def listar(
    _: Usuario = Depends(exige("sesion.cerrar")),
    db: Session = Depends(obtener_db),
) -> dict:
    filas = db.execute(
        text(
            """
            SELECT id::text AS id, nombre_archivo, estado, actualizado_en
            FROM lotes_importacion
            WHERE estado IN ('completado', 'finalizado_con_errores', 'cancelado')
              AND formato IN ('csv', 'xlsx')
            ORDER BY actualizado_en DESC
            LIMIT 8
            """
        )
    ).all()
    return {
        "avisos": [
            {
                "id": fila.id,
                "nivel": "error" if fila.estado == "finalizado_con_errores" else "exito",
                "tipo": _TIPOS.get(fila.estado, "aviso"),
                "titulo": _TITULOS.get(fila.estado, "Importación"),
                "mensaje": f"La importación «{fila.nombre_archivo}» {_TEXTOS.get(fila.estado, fila.estado)}.",
                "texto": f"La importación «{fila.nombre_archivo}» {_TEXTOS.get(fila.estado, fila.estado)}.",
                "fecha": fila.actualizado_en.isoformat(),
                "leida": False,
            }
            for fila in filas
        ]
    }
