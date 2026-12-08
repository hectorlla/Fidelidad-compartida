# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Recorridos HTTP de acceso con CSRF activo y datos ficticios."""

import re
import tempfile
import unittest
from pathlib import Path

from flask_migrate import upgrade

from app import crear_app
from app.datos import consultar_uno
from app.demostracion import cargar_demostracion
from app.extensiones import db


def enviar_formulario(cliente, ruta, datos, pagina=None):
    if pagina is None:
        pagina = ruta
    respuesta = cliente.get(pagina, follow_redirects=True)
    coincidencia = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', respuesta.text)
    if coincidencia is None:
        raise AssertionError("El formulario no tiene token CSRF")
    datos = dict(datos)
    datos["csrf_token"] = coincidencia.group(1)
    return cliente.post(ruta, data=datos, follow_redirects=True)


class PruebasAcceso(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        ruta = Path(self.carpeta.name) / "acceso.sqlite"
        self.app = crear_app({"TESTING": True, "SECRET_KEY": "pruebas",
                              "SQLALCHEMY_DATABASE_URI": "sqlite:///" + ruta.as_posix()})
        with self.app.app_context():
            upgrade()
            cargar_demostracion("ClaveFicticia123!")
        self.cliente = self.app.test_client()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.engine.dispose()
        self.carpeta.cleanup()

    def test_registro_acceso_y_cierre(self):
        # Una cuenta nueva puede iniciar y cerrar sesión. El panel vuelve a pedir acceso al salir.
        datos = {"identificador": "nueva.demo", "password": "ClaveFicticia123!"}
        respuesta = enviar_formulario(self.cliente, "/registro", datos)
        self.assertIn("Cuenta creada", respuesta.text)
        respuesta = enviar_formulario(self.cliente, "/entrar", datos)
        self.assertIn("nueva.demo", respuesta.text)
        respuesta = enviar_formulario(self.cliente, "/salir", {}, pagina="/panel")
        self.assertIn("Sesión cerrada", respuesta.text)
        self.assertEqual(self.cliente.get("/panel").status_code, 302)

    def test_duplicado_y_rol_reservado_no_crean_cuentas(self):
        # El registro rechaza identificadores duplicados y peticiones con roles reservados.
        datos = {"identificador": "cliente1.demo", "password": "ClaveFicticia123!"}
        respuesta = enviar_formulario(self.cliente, "/registro", datos)
        self.assertIn("ya está registrado", respuesta.text)
        datos["identificador"] = "intruso.demo"
        datos["rol"] = "ADMIN"
        respuesta = enviar_formulario(self.cliente, "/registro", datos)
        self.assertIn("solo permite crear cuentas de cliente", respuesta.text)
        with self.app.app_context():
            with db.engine.connect() as conexion:
                self.assertEqual(consultar_uno(conexion, "SELECT COUNT(*) AS n FROM usuarios")["n"], 8)

    def test_clave_incorrecta_no_abre_sesion(self):
        # Una contraseña incorrecta mantiene el panel protegido.
        respuesta = enviar_formulario(self.cliente, "/entrar",
                                       {"identificador": "cliente1.demo", "password": "incorrecta"})
        self.assertIn("Revisa el identificador", respuesta.text)
        self.assertEqual(self.cliente.get("/panel").status_code, 302)

    def test_registro_sin_csrf_no_guarda(self):
        # El formulario de registro exige un token CSRF válido.
        respuesta = self.cliente.post("/registro", data={"identificador": "intruso", "password": "ClaveFicticia123!"})
        self.assertEqual(respuesta.status_code, 400)
