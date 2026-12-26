"""Sincronización Oracle COAC_CORE hacia PostGIS (HU-85 / PDGMC-102).

Revision ID: 0008_sincronizacion_oracle
Revises: 0007_socio_cedula_correo
Create Date: 2026-12-26

Guarda el corte de las cuatro vistas de solo lectura y el lote auditable
de cada sincronización. Las ubicaciones del mapa siguen en `ubicaciones`.
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0008_sincronizacion_oracle"
down_revision = "0007_socio_cedula_correo"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "lotes_sincronizacion",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("lote_importacion_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("fecha", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actualizado_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("estado", sa.String(40), nullable=False),
        sa.Column("conteos", postgresql.JSONB, nullable=False),
        sa.Column("mensaje", sa.String(400), nullable=True),
        sa.ForeignKeyConstraint(["lote_importacion_id"], ["lotes_importacion.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["actor_id"], ["usuarios.id"], ondelete="RESTRICT"),
        sa.CheckConstraint(
            "estado IN ('ejecutandose', 'completado', 'fallido')",
            name="ck_lotes_sincronizacion_estado",
        ),
    )
    op.create_index("ix_lotes_sincronizacion_fecha", "lotes_sincronizacion", ["fecha"])
    op.create_index("ix_lotes_sincronizacion_estado", "lotes_sincronizacion", ["estado"])

    op.create_table(
        "coac_zonas",
        sa.Column("codigo_zona", sa.String(16), primary_key=True),
        sa.Column("provincia", sa.String(80), nullable=False),
        sa.Column("canton", sa.String(80), nullable=False),
        sa.Column("parroquia", sa.String(80), nullable=False),
        sa.Column("poblacion_inec", sa.Integer, nullable=False),
        sa.Column("hogares_negocios_inec", sa.Integer, nullable=False),
        sa.Column("latitud_centroide", sa.Numeric(10, 6), nullable=True),
        sa.Column("longitud_centroide", sa.Numeric(10, 6), nullable=True),
        sa.Column("sincronizado_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lote_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(["lote_id"], ["lotes_sincronizacion.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_coac_zonas_parroquia", "coac_zonas", ["provincia", "canton", "parroquia"])

    op.create_table(
        "coac_sucursales",
        sa.Column("csucursal", sa.String(16), primary_key=True),
        sa.Column("nombre_agencia", sa.String(120), nullable=False),
        sa.Column("codigo_zona", sa.String(16), nullable=False),
        sa.Column("provincia", sa.String(80), nullable=False),
        sa.Column("canton", sa.String(80), nullable=False),
        sa.Column("parroquia", sa.String(80), nullable=False),
        sa.Column("latitud", sa.Numeric(10, 6), nullable=False),
        sa.Column("longitud", sa.Numeric(10, 6), nullable=False),
        sa.Column("poblacion_inec", sa.Integer, nullable=True),
        sa.Column("hogares_negocios_inec", sa.Integer, nullable=True),
        sa.Column("sincronizado_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lote_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(["codigo_zona"], ["coac_zonas.codigo_zona"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["lote_id"], ["lotes_sincronizacion.id"], ondelete="SET NULL"),
    )
    op.execute("ALTER TABLE coac_sucursales ADD COLUMN geom geometry(Point, 4326)")
    op.execute("CREATE INDEX ix_coac_sucursales_geom ON coac_sucursales USING GIST (geom)")

    op.create_table(
        "coac_socios",
        sa.Column("numero_socio", sa.String(16), primary_key=True),
        sa.Column("codigo_zona", sa.String(16), nullable=False),
        sa.Column("provincia", sa.String(80), nullable=False),
        sa.Column("canton", sa.String(80), nullable=False),
        sa.Column("parroquia", sa.String(80), nullable=False),
        sa.Column("latitud", sa.Numeric(10, 6), nullable=False),
        sa.Column("longitud", sa.Numeric(10, 6), nullable=False),
        sa.Column("genero", sa.String(16), nullable=True),
        sa.Column("fecha_nacimiento", sa.Date, nullable=True),
        sa.Column("etnia", sa.String(40), nullable=True),
        sa.Column("nivel_instruccion", sa.String(40), nullable=True),
        sa.Column("cabeza_hogar", sa.String(1), nullable=True),
        sa.Column("recibio_capacitacion", sa.String(1), nullable=True),
        sa.Column("saldo_ahorros", sa.Numeric(14, 2), nullable=False),
        sa.Column("monto_dpf", sa.Numeric(14, 2), nullable=False),
        sa.Column("tiene_ahorro_activo", sa.String(1), nullable=False),
        sa.Column("tiene_dpf_activo", sa.String(1), nullable=False),
        sa.Column("tiene_credito_vigente", sa.String(1), nullable=False),
        sa.Column("ubicacion_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("sincronizado_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lote_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(["codigo_zona"], ["coac_zonas.codigo_zona"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["ubicacion_id"], ["ubicaciones.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["lote_id"], ["lotes_sincronizacion.id"], ondelete="SET NULL"),
    )
    op.execute("ALTER TABLE coac_socios ADD COLUMN geom geometry(Point, 4326)")
    op.execute("CREATE INDEX ix_coac_socios_geom ON coac_socios USING GIST (geom)")
    op.create_index("ix_coac_socios_zona", "coac_socios", ["codigo_zona"])

    op.create_table(
        "coac_cartera",
        sa.Column("id_credito", sa.String(20), primary_key=True),
        sa.Column("numero_socio", sa.String(16), nullable=False),
        sa.Column("csucursal", sa.String(16), nullable=False),
        sa.Column("codigo_zona", sa.String(16), nullable=False),
        sa.Column("provincia", sa.String(80), nullable=False),
        sa.Column("canton", sa.String(80), nullable=False),
        sa.Column("parroquia", sa.String(80), nullable=False),
        sa.Column("latitud", sa.Numeric(10, 6), nullable=True),
        sa.Column("longitud", sa.Numeric(10, 6), nullable=True),
        sa.Column("tipo_credito", sa.String(40), nullable=False),
        sa.Column("saldo_cartera", sa.Numeric(14, 2), nullable=False),
        sa.Column("saldo_vencido", sa.Numeric(14, 2), nullable=False),
        sa.Column("saldo_ndi", sa.Numeric(14, 2), nullable=False),
        sa.Column("dias_mora", sa.Integer, nullable=False),
        sa.Column("provision", sa.Numeric(14, 2), nullable=False),
        sa.Column("estado_credito", sa.String(20), nullable=False),
        sa.Column("fecha_corte", sa.Date, nullable=True),
        sa.Column("sincronizado_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lote_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(["numero_socio"], ["coac_socios.numero_socio"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["lote_id"], ["lotes_sincronizacion.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_coac_cartera_socio", "coac_cartera", ["numero_socio"])
    op.create_index("ix_coac_cartera_provincia", "coac_cartera", ["provincia"])

    op.create_table(
        "coac_visitas",
        sa.Column("id_visita", sa.String(20), primary_key=True),
        sa.Column("numero_socio", sa.String(16), nullable=False),
        sa.Column("csucursal", sa.String(16), nullable=False),
        sa.Column("codigo_zona", sa.String(16), nullable=False),
        sa.Column("provincia", sa.String(80), nullable=False),
        sa.Column("canton", sa.String(80), nullable=False),
        sa.Column("parroquia", sa.String(80), nullable=False),
        sa.Column("latitud", sa.Numeric(10, 6), nullable=True),
        sa.Column("longitud", sa.Numeric(10, 6), nullable=True),
        sa.Column("codigo_oficial", sa.String(16), nullable=False),
        sa.Column("fecha_visita", sa.Date, nullable=False),
        sa.Column("resultado", sa.String(40), nullable=False),
        sa.Column("monto_colocado", sa.Numeric(14, 2), nullable=False),
        sa.Column("sincronizado_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lote_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(["numero_socio"], ["coac_socios.numero_socio"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["lote_id"], ["lotes_sincronizacion.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_coac_visitas_socio", "coac_visitas", ["numero_socio"])
    op.create_index("ix_coac_visitas_fecha", "coac_visitas", ["fecha_visita"])


def downgrade() -> None:
    op.drop_index("ix_coac_visitas_fecha", table_name="coac_visitas")
    op.drop_index("ix_coac_visitas_socio", table_name="coac_visitas")
    op.drop_table("coac_visitas")
    op.drop_index("ix_coac_cartera_provincia", table_name="coac_cartera")
    op.drop_index("ix_coac_cartera_socio", table_name="coac_cartera")
    op.drop_table("coac_cartera")
    op.drop_index("ix_coac_socios_zona", table_name="coac_socios")
    op.execute("DROP INDEX IF EXISTS ix_coac_socios_geom")
    op.drop_table("coac_socios")
    op.execute("DROP INDEX IF EXISTS ix_coac_sucursales_geom")
    op.drop_table("coac_sucursales")
    op.drop_index("ix_coac_zonas_parroquia", table_name="coac_zonas")
    op.drop_table("coac_zonas")
    op.drop_index("ix_lotes_sincronizacion_estado", table_name="lotes_sincronizacion")
    op.drop_index("ix_lotes_sincronizacion_fecha", table_name="lotes_sincronizacion")
    op.drop_table("lotes_sincronizacion")
