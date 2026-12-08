# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Arranque mínimo de la aplicación, sin operaciones de negocio todavía."""

import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask

from app.extensiones import csrf, db, migraciones
from app.rutas import icono, inicio, panel
from app.demostracion import comando_demo
from app.rutas_acceso import acceso
from app.seguridad import sesiones
from app.rutas_cliente import cliente
from app.rutas_admin import admin
from app.rutas_estacion import estacion
from app.errores import registrar_errores
from app.validaciones import mostrar_euros, mostrar_puntos
from app.auditoria import comando_comprobar_datos


def crear_app(configuracion_pruebas=None):
    """Preparar Flask y permitir una configuración separada para las pruebas."""
    raiz = Path(__file__).resolve().parent.parent
    load_dotenv(raiz / ".env")

    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY")
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///fidelizacion.sqlite"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

    # Las pruebas pueden usar una base temporal en lugar de la base local.
    if configuracion_pruebas is not None:
        app.config.update(configuracion_pruebas)

    if not app.config["SECRET_KEY"]:
        raise ValueError("Falta SECRET_KEY. Consultar la configuración del README.")

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    db.init_app(app)
    csrf.init_app(app)
    migraciones.init_app(app, db)
    sesiones.init_app(app)
    # Cada grupo de rutas reúne las pantallas de acceso o de uno de los perfiles.
    app.register_blueprint(acceso)
    app.register_blueprint(cliente)
    app.register_blueprint(admin)
    app.register_blueprint(estacion)
    registrar_errores(app)
    app.jinja_env.filters["euros"] = mostrar_euros
    app.jinja_env.filters["puntos"] = mostrar_puntos
    app.add_url_rule("/", view_func=inicio)
    app.add_url_rule("/panel", view_func=panel)
    app.add_url_rule("/favicon.ico", view_func=icono)
    app.cli.add_command(comando_demo)
    app.cli.add_command(comando_comprobar_datos)
    return app
