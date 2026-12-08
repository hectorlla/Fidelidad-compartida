# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Crear grupos e incorporar miembros con operaciones completas."""

from app.datos import consultar_uno, ejecutar
from app.extensiones import db
from app.seguridad import exigir_rol


def obtener_pertenencia(conexion, usuario_id, obligatoria=True):
    exigir_rol(conexion, usuario_id, "CLIENTE")
    grupo = consultar_uno(conexion, """SELECT p.id AS pertenencia_id, p.grupo_id,
                          g.programa_id,g.nombre,g.puntos,g.saldo_centimos
                          FROM pertenencias p JOIN grupos g ON g.id=p.grupo_id
                          WHERE p.usuario_id=:id AND p.hasta IS NULL AND g.programa_id=1""",
                          {"id": usuario_id})
    if grupo is None and obligatoria:
        raise ValueError("Todavía no perteneces a un grupo")
    return grupo


def crear_grupo(usuario_id):
    with db.engine.connect().execution_options(escritura=True) as conexion:
        with conexion.begin():
            if obtener_pertenencia(conexion, usuario_id, obligatoria=False):
                raise ValueError("Ya perteneces a un grupo. No se puede crear otro")
            usuario = consultar_uno(conexion, "SELECT identificador FROM usuarios WHERE id=:id", {"id": usuario_id})
            grupo = ejecutar(conexion, "INSERT INTO grupos (programa_id,nombre) VALUES (1,:nombre)",
                             {"nombre": "Grupo de " + usuario["identificador"]})
            ejecutar(conexion, "INSERT INTO pertenencias (usuario_id,grupo_id) VALUES (:id,:grupo)",
                     {"id": usuario_id, "grupo": grupo.lastrowid})
            return grupo.lastrowid


def invitar_cliente(usuario_id, destinatario):
    with db.engine.connect().execution_options(escritura=True) as conexion:
        with conexion.begin():
            grupo = obtener_pertenencia(conexion, usuario_id)
            cuenta = consultar_uno(conexion, "SELECT id FROM usuarios WHERE identificador=:nombre AND activo=1",
                                   {"nombre": destinatario.strip().lower()})
            if cuenta is None:
                raise ValueError("No encontramos esa cuenta. Revisa el identificador")
            exigir_rol(conexion, cuenta["id"], "CLIENTE")
            if cuenta["id"] == usuario_id:
                raise ValueError("No puedes enviarte una invitación a tu propia cuenta")
            previa = consultar_uno(conexion, """SELECT id FROM invitaciones WHERE grupo_id=:grupo
                                   AND destinatario_id=:destino AND estado='PENDIENTE'""",
                                   {"grupo": grupo["grupo_id"], "destino": cuenta["id"]})
            if previa:
                raise ValueError("Ya hay una invitación pendiente para esa cuenta")
            resultado = ejecutar(conexion, """INSERT INTO invitaciones (grupo_id,emisor_id,destinatario_id)
                                 VALUES (:grupo,:emisor,:destino)""",
                                 {"grupo": grupo["grupo_id"], "emisor": usuario_id, "destino": cuenta["id"]})
            return resultado.lastrowid


def aceptar_invitacion(usuario_id, invitacion_id):
    with db.engine.connect().execution_options(escritura=True) as conexion:
        with conexion.begin():
            exigir_rol(conexion, usuario_id, "CLIENTE")
            invitacion = consultar_uno(conexion, "SELECT * FROM invitaciones WHERE id=:id", {"id": invitacion_id})
            if invitacion is None or invitacion["destinatario_id"] != usuario_id:
                raise PermissionError("La invitación no está disponible para esta cuenta")
            if invitacion["estado"] != "PENDIENTE":
                raise ValueError("La invitación ya fue aceptada")
            if obtener_pertenencia(conexion, usuario_id, obligatoria=False):
                raise ValueError("Ya perteneces a un grupo. No se transfieren puntos ni saldo")
            # La incorporación y la aceptación se guardan juntas.
            pertenencia = ejecutar(conexion, "INSERT INTO pertenencias (usuario_id,grupo_id) VALUES (:id,:grupo)",
                                   {"id": usuario_id, "grupo": invitacion["grupo_id"]})
            ejecutar(conexion, """UPDATE invitaciones SET estado='ACEPTADA',pertenencia_id=:pertenencia,
                     aceptada_en=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=:id""",
                     {"pertenencia": pertenencia.lastrowid, "id": invitacion_id})
