# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Registro de clientes con hash y confirmación de todos sus datos juntos."""

from werkzeug.security import generate_password_hash

from app.datos import consultar_uno, ejecutar
from app.extensiones import db


def registrar_cliente(identificador, password):
    identificador = identificador.strip().lower()
    if not identificador or len(identificador) > 80:
        raise ValueError("El identificador debe tener entre 1 y 80 caracteres")
    if len(password) < 8 or len(password) > 200:
        raise ValueError("La contraseña debe tener entre 8 y 200 caracteres")
    password_hash = generate_password_hash(password)
    with db.engine.connect().execution_options(escritura=True) as conexion:
        with conexion.begin():
            existente = consultar_uno(conexion, "SELECT id FROM usuarios WHERE identificador=:nombre",
                                      {"nombre": identificador})
            if existente:
                raise ValueError("Este identificador ya está registrado")
            resultado = ejecutar(conexion, """INSERT INTO usuarios (identificador,password_hash)
                                 VALUES (:nombre,:hash)""",
                                 {"nombre": identificador, "hash": password_hash})
            # Guardar el rol en la misma transacción deja la cuenta lista para iniciar sesión.
            ejecutar(conexion, "INSERT INTO usuario_roles VALUES (:id,'CLIENTE')",
                     {"id": resultado.lastrowid})
            return resultado.lastrowid
