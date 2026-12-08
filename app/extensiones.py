# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Objetos de las bibliotecas compartidos por la aplicación."""

from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import event
from sqlalchemy.engine import Engine


db = SQLAlchemy()
migraciones = Migrate()
csrf = CSRFProtect()


def activar_claves_foraneas(conexion, registro):
    """SQLite necesita activar las relaciones en cada conexión nueva."""
    # SQLAlchemy controlará también el inicio de las transacciones de SQLite.
    conexion.isolation_level = None
    cursor = conexion.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")
    cursor.close()


def iniciar_transaccion(conexion):
    """Las operaciones de escritura leen el saldo después de obtener el turno."""
    if conexion.get_execution_options().get("escritura"):
        # Obtener el turno antes de leer evita que dos confirmaciones usen el mismo saldo.
        conexion.exec_driver_sql("BEGIN IMMEDIATE")
    else:
        conexion.exec_driver_sql("BEGIN")


# SQLAlchemy llama a esta función cada vez que abre una conexión SQLite.
event.listen(Engine, "connect", activar_claves_foraneas)
event.listen(Engine, "begin", iniciar_transaccion)
