# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Registro, inicio y cierre de sesión, sin permisos recibidos del navegador."""

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from werkzeug.security import check_password_hash

from app.datos import consultar_uno
from app.extensiones import db
from app.formularios import FormularioAcceso, FormularioRegistro
from app.seguridad import cargar_usuario
from app.servicios_cuentas import registrar_cliente

acceso = Blueprint("acceso", __name__)


@acceso.route("/entrar", methods=["GET", "POST"])
def entrar():
    if current_user.is_authenticated:
        return redirect(url_for("panel"))
    formulario = FormularioAcceso()
    error = None
    if formulario.validate_on_submit():
        with db.engine.connect() as conexion:
            cuenta = consultar_uno(conexion, "SELECT * FROM usuarios WHERE identificador=:nombre AND activo=1",
                                   {"nombre": formulario.identificador.data.strip().lower()})
        if cuenta and check_password_hash(cuenta["password_hash"], formulario.password.data):
            # Limpiar la sesión anterior antes de identificar la nueva cuenta.
            session.clear()
            login_user(cargar_usuario(cuenta["id"]))
            flash("Sesión iniciada", "exito")
            return redirect(url_for("panel"))
        error = "Revisa el identificador y la contraseña."
    return render_template("acceso.html", formulario=formulario, registro=False, error=error)


@acceso.route("/registro", methods=["GET", "POST"])
def registro():
    formulario = FormularioRegistro()
    error = None
    if formulario.validate_on_submit():
        try:
            # La cuenta pública recibe su rol en el servidor.
            if "rol" in request.form or "roles" in request.form or "activo" in request.form:
                raise ValueError("El registro público solo permite crear cuentas de cliente")
            registrar_cliente(formulario.identificador.data, formulario.password.data)
            flash("Cuenta creada. Ya puedes iniciar sesión.", "exito")
            return redirect(url_for("acceso.entrar"))
        except ValueError as fallo:
            error = str(fallo)
    return render_template("acceso.html", formulario=formulario, registro=True, error=error)


@acceso.post("/salir")
@login_required
def salir():
    logout_user()
    session.clear()
    flash("Sesión cerrada", "exito")
    return redirect(url_for("acceso.entrar"))
