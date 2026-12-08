# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Pruebas del entorno. Todavía no validan casos de uso del producto."""

import tempfile
import unittest
from pathlib import Path

from sqlalchemy import text

from app import crear_app
from app.extensiones import db


class PruebasEntorno(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        archivo = Path(self.carpeta.name) / "prueba.sqlite"
        self.app = crear_app({
            "TESTING": True,
            "SECRET_KEY": "clave-solo-para-pruebas",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///" + archivo.as_posix(),
        })

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.engine.dispose()
        self.carpeta.cleanup()

    def test_pagina_inicial(self):
        # La página inicial lleva a la pantalla de acceso.
        respuesta = self.app.test_client().get("/", follow_redirects=True)
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("Accede a tu cuenta", respuesta.text)

    def test_rechaza_arranque_sin_clave(self):
        # La aplicación exige una clave de sesión para arrancar.
        with self.assertRaises(ValueError):
            crear_app({"SECRET_KEY": ""})

    def test_relaciones_activadas(self):
        # Cada conexión a SQLite activa la comprobación de claves foráneas.
        with self.app.app_context():
            with db.engine.connect() as conexion:
                resultado = conexion.execute(text("PRAGMA foreign_keys"))
                self.assertEqual(resultado.scalar(), 1)

    def test_guardado_consulta_y_reapertura(self):
        # Tabla exclusiva de esta prueba. No añade funciones ni tablas al producto.
        # Un dato guardado puede consultarse después de volver a abrir la base.
        with self.app.app_context():
            with db.engine.begin() as conexion:
                conexion.execute(text("CREATE TABLE prueba (nombre TEXT NOT NULL) STRICT"))
                conexion.execute(text("INSERT INTO prueba VALUES (:nombre)"),
                                 {"nombre": "dato ficticio"})
            db.engine.dispose()
            with db.engine.connect() as conexion:
                resultado = conexion.execute(text("SELECT nombre FROM prueba"))
                self.assertEqual(resultado.scalar(), "dato ficticio")

    def test_reversion_de_escritura(self):
        # Si falla una escritura, la transacción revierte los datos añadidos.
        with self.app.app_context():
            with db.engine.begin() as conexion:
                conexion.execute(text("CREATE TABLE prueba (numero INTEGER) STRICT"))
            with self.assertRaises(ValueError):
                with db.engine.begin() as conexion:
                    conexion.execute(text("INSERT INTO prueba VALUES (1)"))
                    raise ValueError("Fallo provocado para comprobar la reversión")
            with db.engine.connect() as conexion:
                cantidad = conexion.execute(text("SELECT COUNT(*) FROM prueba"))
                self.assertEqual(cantidad.scalar(), 0)

    def test_csrf_activo(self):
        # La protección CSRF está activa y rechaza peticiones de escritura sin token.
        self.assertTrue(self.app.config["WTF_CSRF_ENABLED"])
        # Ruta exclusiva de prueba. No existe en la aplicación normal.
        self.app.add_url_rule("/prueba", view_func=self.accion_prueba, methods=["POST"])
        respuesta = self.app.test_client().post("/prueba")
        self.assertEqual(respuesta.status_code, 400)

    def accion_prueba(self):
        return "Acción recibida"
