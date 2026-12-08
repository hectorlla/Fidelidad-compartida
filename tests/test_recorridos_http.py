# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Recorridos integrados con sesión, CSRF y comprobación de datos finales."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from flask_migrate import upgrade

from app import crear_app
from app.datos import consultar_lista, consultar_uno, ejecutar
from app.demostracion import cargar_demostracion
from app.extensiones import db
from test_acceso import enviar_formulario


class PruebasRecorridosHTTP(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        ruta = Path(self.carpeta.name) / "recorridos.sqlite"
        self.app = crear_app({"TESTING": True, "SECRET_KEY": "pruebas",
                              "SQLALCHEMY_DATABASE_URI": "sqlite:///" + ruta.as_posix()})
        with self.app.app_context():
            upgrade()
            cargar_demostracion("ClaveFicticia123!")

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.engine.dispose()
        self.carpeta.cleanup()

    def entrar(self, nombre):
        cliente = self.app.test_client()
        respuesta = enviar_formulario(cliente, "/entrar", {"identificador": nombre, "password": "ClaveFicticia123!"})
        self.assertIn("Sesión iniciada", respuesta.text)
        return cliente

    def publicar(self):
        administrador = self.entrar("admin.demo")
        datos = {"tasa": "1", "umbral1": "1000", "umbral2": "2500", "umbral3": "5000",
                 "recompensa1": "10", "recompensa2": "30", "recompensa3": "60", "accion": "revisar"}
        respuesta = enviar_formulario(administrador, "/admin/programa", datos)
        self.assertIn("Revisar y publicar condiciones", respuesta.text)
        datos["accion"] = "publicar"
        respuesta = enviar_formulario(administrador, "/admin/programa", datos)
        self.assertIn("Condiciones publicadas", respuesta.text)
        return administrador

    def preparar(self, estacion, nombre, referencia, importe):
        datos = {"cliente": nombre, "referencia": referencia, "fecha": "2026-10-25", "importe": importe}
        respuesta = enviar_formulario(estacion, "/estacion/nuevo", datos)
        self.assertIn("Repostaje preparado", respuesta.text)
        preparado_id = int(respuesta.request.path.split("/")[-1])
        return preparado_id

    def confirmar(self, estacion, preparado_id, revision=None):
        datos = {}
        if revision is not None:
            datos["revision"] = revision
        return enviar_formulario(estacion, "/estacion/repostajes/" + str(preparado_id), datos)

    def test_crear_grupo_invitacion_y_aceptacion_sin_transferencias(self):
        # Crear e invitar a un miembro por HTTP mantiene un solo grupo por cuenta y el saldo inicial en cero.
        creador = self.entrar("sin.grupo.demo")
        respuesta = enviar_formulario(creador, "/cliente/crear-grupo", {})
        self.assertIn("Grupo creado", respuesta.text)
        respuesta = enviar_formulario(creador, "/cliente/crear-grupo", {})
        self.assertIn("Ya perteneces", respuesta.text)
        nuevo = self.app.test_client()
        enviar_formulario(nuevo, "/registro", {"identificador": "invitado.demo", "password": "ClaveFicticia123!"})
        respuesta = enviar_formulario(creador, "/cliente/invitar", {"identificador": "invitado.demo"})
        self.assertIn("Invitación enviada", respuesta.text)
        invitado = self.entrar("invitado.demo")
        respuesta = enviar_formulario(invitado, "/cliente/invitaciones/1/aceptar", {}, pagina="/cliente/invitaciones")
        self.assertIn("Invitación aceptada", respuesta.text)
        respuesta = enviar_formulario(invitado, "/cliente/invitaciones/1/aceptar", {}, pagina="/cliente/invitaciones")
        self.assertIn("ya fue aceptada", respuesta.text)
        with self.app.app_context():
            with db.engine.connect() as conexion:
                grupo = consultar_uno(conexion, "SELECT * FROM grupos WHERE id=2")
                self.assertEqual(grupo["puntos"], 0)
                self.assertEqual(grupo["saldo_centimos"], 0)

    def recorrido_compartido(self, aportaciones):
        self.publicar()
        estacion = self.entrar("estacion.demo")
        for numero, aportacion in enumerate(aportaciones, start=1):
            nombre, importe = aportacion
            preparado = self.preparar(estacion, nombre, "APORTE-" + str(numero), importe)
            respuesta = self.confirmar(estacion, preparado)
            self.assertIn("Operación confirmada", respuesta.text)
        casos = [("cliente1.demo", "60", "50"), ("cliente2.demo", "40", "30")]
        for numero, caso in enumerate(casos, start=1):
            nombre, total, descuento = caso
            preparado = self.preparar(estacion, nombre, "CANJE-" + str(numero), total)
            cliente = self.entrar(nombre)
            datos = {"preparado": preparado, "descuento": descuento, "accion": "revisar"}
            respuesta = enviar_formulario(cliente, "/cliente/canje", datos)
            self.assertIn("Quedaría por pagar", respuesta.text)
            datos["accion"] = "guardar"
            respuesta = enviar_formulario(cliente, "/cliente/canje", datos)
            self.assertIn("Solicitud pendiente", respuesta.text)
            respuesta = self.confirmar(estacion, preparado, "1")
            self.assertIn("Operación confirmada", respuesta.text)
        with self.app.app_context():
            with db.engine.connect() as conexion:
                grupo = consultar_uno(conexion, "SELECT * FROM grupos WHERE id=1")
                self.assertEqual(grupo["puntos"], 5020)
                self.assertEqual(grupo["saldo_centimos"], 2000)
                self.assertEqual(consultar_uno(conexion, "SELECT coincide FROM conciliacion WHERE grupo_id=1")["coincide"], 1)
        self.assertIn("20,00 €", cliente.get("/cliente/resumen").text)

    def test_tres_cuentas_recompensa_y_dos_canjes_parciales(self):
        # Tres clientes alcanzan los niveles y dos de ellos completan canjes parciales.
        self.recorrido_compartido([("cliente1.demo", "1000"), ("cliente2.demo", "1500"), ("cliente3.demo", "2500")])

    def test_cinco_cuentas_de_la_memoria_y_canjes_parciales(self):
        # Cinco cuentas distintas aportan al grupo compartido y completan el recorrido con dos canjes parciales.
        self.recorrido_compartido([("cliente1.demo", "1000"), ("cliente2.demo", "1000"),
                                    ("cliente3.demo", "1000"), ("cliente4.demo", "1000"), ("cliente5.demo", "1000")])
        with self.app.app_context():
            with db.engine.connect() as conexion:
                cuentas = consultar_uno(conexion, "SELECT COUNT(DISTINCT cliente_id) AS n FROM repostajes")
                self.assertEqual(cuentas["n"], 5)

    def test_roles_identificadores_ajenos_y_csrf(self):
        # Las rutas comprueban la sesión, el rol, el acceso a los datos del grupo y el token CSRF.
        cliente = self.entrar("cliente1.demo")
        administrador = self.entrar("admin.demo")
        estacion = self.entrar("estacion.demo")
        self.assertEqual(cliente.get("/estacion/operaciones").status_code, 403)
        self.assertEqual(administrador.get("/estacion/nuevo").status_code, 403)
        self.assertEqual(estacion.get("/admin/programa").status_code, 403)
        self.assertEqual(cliente.get("/cliente/resumen?grupo_id=999").status_code, 403)
        self.assertEqual(cliente.get("/cliente/solicitudes/999/corregir").status_code, 403)
        self.assertEqual(cliente.post("/cliente/crear-grupo").status_code, 400)
        self.assertEqual(self.app.test_client().get("/estacion/operaciones").status_code, 302)

    def test_fallo_http_no_deja_cambios_y_permite_reintentar(self):
        # Un error al confirmar desde el formulario revierte la operación y permite repetirla.
        self.publicar()
        estacion = self.entrar("estacion.demo")
        with patch("app.servicios_operaciones.guardar_movimientos", side_effect=ValueError("No se pudo guardar")):
            respuesta = self.confirmar(estacion, 1)
        self.assertIn("No se pudo guardar", respuesta.text)
        with self.app.app_context():
            with db.engine.connect() as conexion:
                self.assertEqual(consultar_uno(conexion, "SELECT COUNT(*) AS n FROM repostajes")["n"], 0)
        respuesta = self.confirmar(estacion, 1)
        self.assertIn("Operación confirmada", respuesta.text)

    def test_cuenta_desactivada_pierde_acceso(self):
        # Una cuenta desactivada pierde el acceso aunque hubiera iniciado sesión.
        cliente = self.entrar("cliente1.demo")
        with self.app.app_context():
            with db.engine.begin() as conexion:
                ejecutar(conexion, "UPDATE usuarios SET activo=0 WHERE id=1")
        self.assertEqual(cliente.get("/cliente/resumen").status_code, 302)

    def test_configuracion_invalida_no_sustituye_anterior(self):
        # Los umbrales repetidos se rechazan y la configuración anterior sigue vigente.
        administrador = self.publicar()
        datos = {"tasa": "2", "umbral1": "1000", "umbral2": "1000", "umbral3": "5000",
                 "recompensa1": "10", "recompensa2": "30", "recompensa3": "60", "accion": "publicar"}
        respuesta = enviar_formulario(administrador, "/admin/programa", datos)
        self.assertIn("distintos y estar ordenados", respuesta.text)
        with self.app.app_context():
            with db.engine.connect() as conexion:
                self.assertEqual(consultar_uno(conexion, "SELECT COUNT(*) AS n FROM configuraciones")["n"], 1)

    def test_invitar_a_cuenta_con_grupo_no_la_incorpora(self):
        # El sistema envía la invitación y rechaza su aceptación si la cuenta ya pertenece a un grupo.
        emisor = self.entrar("sin.grupo.demo")
        enviar_formulario(emisor, "/cliente/crear-grupo", {})
        respuesta = enviar_formulario(emisor, "/cliente/invitar", {"identificador": "cliente1.demo"})
        self.assertIn("Invitación enviada", respuesta.text)
        destinatario = self.entrar("cliente1.demo")
        respuesta = enviar_formulario(destinatario, "/cliente/invitaciones/1/aceptar", {}, pagina="/cliente/invitaciones")
        self.assertIn("Ya perteneces a un grupo", respuesta.text)
        with self.app.app_context():
            with db.engine.connect() as conexion:
                pertenencia = consultar_uno(conexion, "SELECT grupo_id FROM pertenencias WHERE usuario_id=1 AND hasta IS NULL")
                self.assertEqual(pertenencia["grupo_id"], 1)

    def test_repostaje_ajeno_existente_no_se_puede_canjear(self):
        # Conocer el identificador de un repostaje ajeno no permite solicitar su canje.
        otro = self.entrar("sin.grupo.demo")
        enviar_formulario(otro, "/cliente/crear-grupo", {})
        estacion = self.entrar("estacion.demo")
        preparado = self.preparar(estacion, "sin.grupo.demo", "AJENO", "20")
        intruso = self.entrar("cliente1.demo")
        respuesta = enviar_formulario(intruso, "/cliente/canje",
                                       {"preparado": preparado, "descuento": "1", "accion": "guardar"})
        self.assertEqual(respuesta.status_code, 403)
        respuesta = intruso.get("/cliente/resumen?grupo_id=2")
        self.assertEqual(respuesta.status_code, 403)
        with self.app.app_context():
            with db.engine.connect() as conexion:
                self.assertEqual(consultar_uno(conexion, "SELECT COUNT(*) AS n FROM solicitudes_canje")["n"], 0)
