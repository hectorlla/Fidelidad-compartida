# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Contrastar el resumen y los movimientos con sus documentos de origen."""

import click

from app.datos import consultar_lista, consultar_uno
from app.extensiones import db


def comprobar_datos(conexion):
    errores = []
    integridad = consultar_uno(conexion, "PRAGMA integrity_check")
    if integridad["integrity_check"] != "ok":
        errores.append("Integridad física de SQLite")
    # Cada consulta devuelve solo las filas que incumplen la comprobación.
    comprobaciones = [
        ("Claves foráneas", "PRAGMA foreign_key_check"),
        ("Resumen del grupo", "SELECT grupo_id FROM conciliacion WHERE coincide=0"),
        ("Aportaciones", """SELECT r.id FROM repostajes r LEFT JOIN movimientos m
          ON m.repostaje_id=r.id AND m.tipo='APORTACION'
          WHERE m.id IS NULL OR m.delta_puntos<>r.puntos OR m.delta_centimos<>0"""),
        ("Canjes", """SELECT r.id FROM repostajes r LEFT JOIN movimientos m
          ON m.repostaje_id=r.id AND m.tipo='CANJE'
          WHERE COALESCE(m.delta_centimos,0)<>-r.descuento_centimos"""),
        ("Recompensas", """SELECT m.id FROM movimientos m WHERE m.tipo='RECOMPENSA'
          AND m.delta_centimos<>(SELECT COALESCE(SUM(c.importe_centimos),0)
                                 FROM recompensas_concedidas c WHERE c.movimiento_id=m.id)"""),
        ("Niveles concedidos", """SELECT c.id FROM recompensas_concedidas c
          JOIN niveles n ON n.id=c.nivel_id JOIN movimientos m ON m.id=c.movimiento_id
          WHERE c.importe_centimos<>n.recompensa_centimos OR m.tipo<>'RECOMPENSA'"""),
    ]
    for nombre, sentencia in comprobaciones:
        if consultar_lista(conexion, sentencia):
            errores.append(nombre)
    return errores


@click.command("comprobar-datos")
def comando_comprobar_datos():
    """Revisar la base local sin modificarla."""
    with db.engine.connect() as conexion:
        errores = comprobar_datos(conexion)
    if errores:
        raise click.ClickException("Se encontraron discrepancias en " + ", ".join(errores))
    click.echo("Integridad, relaciones, saldos y documentos de origen coinciden.")
