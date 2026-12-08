# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Consultas parametrizadas pequeñas para mantener visible el SQL."""

from sqlalchemy import text


# SQLAlchemy recibe la sentencia y sus valores por separado.
def consultar_uno(conexion, sentencia, parametros=None):
    resultado = conexion.execute(text(sentencia), parametros)
    filas = resultado.mappings()
    return filas.first()


def consultar_lista(conexion, sentencia, parametros=None):
    resultado = conexion.execute(text(sentencia), parametros)
    filas = resultado.mappings()
    return filas.all()


def ejecutar(conexion, sentencia, parametros=None):
    return conexion.execute(text(sentencia), parametros)
