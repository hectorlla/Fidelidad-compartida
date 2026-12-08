# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Respuestas sin detalles internos de SQL ni confirmaciones de acciones rechazadas."""

from flask import render_template
from flask_wtf.csrf import CSRFError
from sqlalchemy.exc import IntegrityError, OperationalError


def permiso_denegado(error):
    return render_template("error.html", titulo="Acceso no permitido", mensaje="La cuenta no tiene permiso para esta operación."), 403


def csrf_incorrecto(error):
    return render_template("error.html", titulo="Formulario caducado o incompleto",
                           mensaje="No se guardaron cambios. Vuelve a abrir el formulario e inténtalo de nuevo."), 400


def integridad_incorrecta(error):
    return render_template("error.html", titulo="No se pudo guardar la operación",
                           mensaje="Los datos ya existen o no cumplen las condiciones. No se aplicaron cambios parciales."), 409


def base_ocupada(error):
    return render_template("error.html", titulo="No se pudo completar la operación",
                           mensaje="La base no está disponible. Comprueba el estado antes de volver a intentarlo."), 409


def registrar_errores(app):
    # Traducir las excepciones de las rutas a mensajes que el usuario pueda entender.
    app.register_error_handler(PermissionError, permiso_denegado)
    app.register_error_handler(CSRFError, csrf_incorrecto)
    app.register_error_handler(IntegrityError, integridad_incorrecta)
    app.register_error_handler(OperationalError, base_ocupada)
