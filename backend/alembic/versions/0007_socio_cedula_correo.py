"""Cédula y correo del potencial socio, nulos en filas ya importadas.

Revision ID: 0007_socio_cedula_correo
Revises: 0006_permisos_ajuste
Create Date: 2026-12-10

Las filas que llegaron por el contrato de 8 columnas no tienen estos datos.
La columna queda nula para no inventar un valor. La ficha nueva los exige.
"""

import sqlalchemy as sa

from alembic import op

revision = "0007_socio_cedula_correo"
down_revision = "0006_permisos_ajuste"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("ubicaciones", sa.Column("cedula", sa.String(length=10), nullable=True))
    op.add_column("ubicaciones", sa.Column("correo", sa.String(length=254), nullable=True))


def downgrade() -> None:
    op.drop_column("ubicaciones", "correo")
    op.drop_column("ubicaciones", "cedula")
