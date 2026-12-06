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


@router.get("")
def listar(
    _: Usuario = Depends(exige("sesion.cerrar")),
    db: Session = Depends(obtener_db),
) -> dict:
    filas = db.execute(
        text(
            """
            SELECT id::text AS id, nombre_archivo, estado
            FROM lotes_importacion
            WHERE estado IN ('completado', 'finalizado_con_errores', 'cancelado')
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
                "texto": f"La importación «{fila.nombre_archivo}» {_TEXTOS.get(fila.estado, fila.estado)}.",
            }
            for fila in filas
        ]
    }
