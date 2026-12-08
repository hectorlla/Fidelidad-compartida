# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Crear el esquema de partida y conservar el SQL junto a su versión."""

import sqlite3
from pathlib import Path

from alembic import op
from sqlalchemy import text

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    archivo = Path(__file__).with_suffix(".sql")
    sentencia = ""
    # complete_statement distingue los puntos y coma internos de los disparadores.
    for linea in archivo.read_text(encoding="utf-8").splitlines():
        sentencia += linea + "\n"
        if sqlite3.complete_statement(sentencia):
            op.execute(text(sentencia))
            sentencia = ""
    if sentencia.strip():
        raise ValueError("La migración contiene una sentencia incompleta")


def downgrade():
    conexion = op.get_bind()
    cantidad = conexion.execute(text("SELECT COUNT(*) FROM usuarios")).scalar()
    if cantidad:
        raise ValueError("No se elimina un esquema que ya contiene cuentas")
    op.execute("DROP VIEW historial")
    op.execute("DROP VIEW conciliacion")
    tablas = [
        "recompensas_concedidas", "movimientos", "repostajes",
        "solicitudes_canje", "repostajes_preparados", "invitaciones",
        "pertenencias", "grupos", "niveles", "programas",
        "configuraciones", "usuario_roles", "roles", "usuarios",
    ]
    for tabla in tablas:
        op.execute("DROP TABLE " + tabla)
