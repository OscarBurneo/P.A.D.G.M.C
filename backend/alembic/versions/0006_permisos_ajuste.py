"""Ajuste de permisos por cuenta, sin cambiar su rol.

Revision ID: 0006_permisos_ajuste
Revises: 0005_mapas_ver_puntos
Create Date: 2026-12-06

Nulo significa que la cuenta usa los permisos de su rol. Una lista sustituye
el conjunto efectivo y no modifica el rol.
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0006_permisos_ajuste"
down_revision = "0005_mapas_ver_puntos"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("usuarios", sa.Column("permisos_ajuste", postgresql.JSONB(astext_type=sa.Text()), nullable=True))


def downgrade() -> None:
    op.drop_column("usuarios", "permisos_ajuste")
