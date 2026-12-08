# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Configuración de Alembic para las migraciones SQL revisadas del proyecto."""

from logging.config import fileConfig

from alembic import context
from flask import current_app

config = context.config
fileConfig(config.config_file_name)
db = current_app.extensions['migrate'].db

# El esquema usa vistas y disparadores escritos y revisados expresamente.
# Una comparación con metadatos vacíos propondría borrar las tablas existentes.
if getattr(config.cmd_opts, 'autogenerate', False):
    raise ValueError('Crear una revisión manual y revisar el SQL. No usar autogenerate.')

if context.is_offline_mode():
    context.configure(url=str(db.engine.url), literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    with db.engine.connect().execution_options(escritura=True) as conexion:
        with conexion.begin():
            context.configure(connection=conexion, transactional_ddl=True)
            context.run_migrations()