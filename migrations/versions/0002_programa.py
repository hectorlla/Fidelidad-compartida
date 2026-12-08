# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Crear el programa único también para una instalación sin datos de demostración."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""INSERT INTO programas (id,nombre)
               SELECT 1,'Programa de la estación' WHERE NOT EXISTS (SELECT 1 FROM programas WHERE id=1)""")


def downgrade():
    # El programa puede estar en uso. La revisión 0001 decide si la base está vacía.
    pass
