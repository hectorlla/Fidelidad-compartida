# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Cargar cuentas ficticias en una base nueva, sin sustituir datos existentes."""

import click
from werkzeug.security import generate_password_hash

from app.datos import consultar_uno, ejecutar
from app.extensiones import db


def cargar_demostracion(password):
    if len(password) < 8:
        raise ValueError("La contraseña de demostración necesita al menos ocho caracteres")
    password_hash = generate_password_hash(password)
    with db.engine.connect().execution_options(escritura=True) as conexion:
        with conexion.begin():
            # La carga de ejemplo requiere una base sin cuentas y deja intacta una base en uso.
            existente = consultar_uno(conexion, "SELECT id FROM usuarios LIMIT 1")
            if existente:
                raise ValueError("La base ya tiene cuentas. Se conservan sus datos")
            cuentas = [
                (1, "cliente1.demo", "CLIENTE"),
                (2, "cliente2.demo", "CLIENTE"),
                (3, "cliente3.demo", "CLIENTE"),
                (4, "cliente4.demo", "CLIENTE"),
                (5, "cliente5.demo", "CLIENTE"),
                (6, "estacion.demo", "ESTACION"),
                (7, "admin.demo", "ADMIN"),
                (8, "sin.grupo.demo", "CLIENTE"),
            ]
            for numero, nombre, rol in cuentas:
                parametros = {"id": numero, "nombre": nombre, "hash": password_hash, "rol": rol}
                ejecutar(conexion, """INSERT INTO usuarios (id, identificador, password_hash)
                         VALUES (:id, :nombre, :hash)""", parametros)
                ejecutar(conexion, "INSERT INTO usuario_roles VALUES (:id, :rol)",
                         {"id": numero, "rol": rol})
            ejecutar(conexion, "UPDATE programas SET nombre='Estación de demostración' WHERE id=1")
            ejecutar(conexion, "INSERT INTO grupos (id,programa_id,nombre) VALUES (1,1,'Grupo de demostración')")
            # Solo las cinco primeras cuentas empiezan dentro del grupo.
            for numero in range(1, 6):
                ejecutar(conexion, """INSERT INTO pertenencias (id,usuario_id,grupo_id)
                         VALUES (:id,:id,1)""", {"id": numero})
            # El ticket se guarda como preparado. Los puntos y el saldo cambian al confirmar.
            ejecutar(conexion, """INSERT INTO repostajes_preparados
                     (programa_id,grupo_id,cliente_id,pertenencia_id,referencia,
                      fecha_repostaje,total_centimos,preparado_por)
                     VALUES (1,1,1,1,'DEMO-001','2026-10-25',6000,6)""")


@click.command("demo")
@click.option("--password", envvar="DEMO_PASSWORD", prompt="Contraseña ficticia",
              hide_input=True, confirmation_prompt=True)
def comando_demo(password):
    """Cargar ocho cuentas, un grupo y un repostaje preparado sin efectos económicos."""
    try:
        cargar_demostracion(password)
    except ValueError as error:
        raise click.ClickException(str(error)) from error
    click.echo("Demo creada. La administración debe publicar las condiciones antes de confirmar repostajes.")
