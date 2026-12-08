# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Primera página para comprobar que Flask sirve una plantilla."""

from flask import redirect, url_for
from flask_login import current_user, login_required


def inicio():
    return redirect(url_for("acceso.entrar"))


def icono():
    return "", 204


@login_required
def panel():
    # El panel envía a cada cuenta a la pantalla de inicio de su perfil.
    if "ADMIN" in current_user.roles:
        return redirect(url_for("admin.programa"))
    if "CLIENTE" in current_user.roles:
        return redirect(url_for("cliente.resumen"))
    return redirect(url_for("estacion.operaciones"))
