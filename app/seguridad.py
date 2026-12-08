# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Cuentas autenticadas y permisos comprobados con los datos del servidor."""

from flask_login import LoginManager, UserMixin

from app.datos import consultar_lista, consultar_uno
from app.extensiones import db

sesiones = LoginManager()
sesiones.login_view = "acceso.entrar"
sesiones.login_message = "Inicia sesión para continuar."


class Usuario(UserMixin):
    """Flask-Login necesita un objeto que represente la cuenta autenticada."""

    def __init__(self, cuenta, roles):
        self.id = str(cuenta["id"])
        self.identificador = cuenta["identificador"]
        self.roles = roles


def exigir_rol(conexion, usuario_id, rol):
    cuenta = consultar_uno(conexion, """SELECT u.id FROM usuarios u
                           JOIN usuario_roles r ON r.usuario_id=u.id
                           WHERE u.id=:id AND u.activo=1 AND r.rol=:rol""",
                           {"id": usuario_id, "rol": rol})
    if cuenta is None:
        raise PermissionError("La cuenta no tiene permiso para esta operación")


@sesiones.user_loader
def cargar_usuario(usuario_id):
    # Volver a consultar el estado y los roles permite aplicar una desactivación durante la sesión.
    with db.engine.connect() as conexion:
        cuenta = consultar_uno(conexion, "SELECT * FROM usuarios WHERE id=:id AND activo=1",
                               {"id": usuario_id})
        if cuenta is None:
            return None
        filas = consultar_lista(conexion, "SELECT rol FROM usuario_roles WHERE usuario_id=:id",
                                {"id": usuario_id})
        roles = []
        for fila in filas:
            roles.append(fila["rol"])
        return Usuario(cuenta, roles)
