# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Dos conexiones independientes intentan modificar el mismo estado a la vez."""

import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

from flask_migrate import upgrade

from app import crear_app
from app.datos import consultar_lista, consultar_uno
from app.demostracion import cargar_demostracion
from app.extensiones import db
from app.servicios_cuentas import registrar_cliente
from app.servicios_grupos import aceptar_invitacion, crear_grupo, invitar_cliente
from app.servicios_operaciones import confirmar_repostaje, preparar_repostaje, solicitar_canje
from app.servicios_programa import publicar_condiciones
from test_acceso import enviar_formulario
import re


class PruebasConcurrencia(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        ruta = Path(self.carpeta.name) / "concurrencia.sqlite"
        self.app = crear_app({"TESTING": True, "SECRET_KEY": "pruebas",
                              "SQLALCHEMY_DATABASE_URI": "sqlite:///" + ruta.as_posix()})
        with self.app.app_context():
            upgrade()
            cargar_demostracion("ClaveFicticia123!")
            publicar_condiciones(7, "1", ["1000", "2500", "5000"], ["10", "30", "60"])

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.engine.dispose()
        self.carpeta.cleanup()

    def intento(self, barrera, funcion, argumentos):
        with self.app.app_context():
            barrera.wait(timeout=10)
            try:
                funcion(*argumentos)
                return "completada"
            except ValueError:
                return "rechazada"

    def ejecutar_dos(self, funcion1, argumentos1, funcion2, argumentos2):
        barrera = Barrier(2)
        with ThreadPoolExecutor(max_workers=2) as trabajadores:
            primera = trabajadores.submit(self.intento, barrera, funcion1, argumentos1)
            segunda = trabajadores.submit(self.intento, barrera, funcion2, argumentos2)
            return [primera.result(timeout=15), segunda.result(timeout=15)]

    def test_dos_canjes_no_gastan_el_mismo_saldo(self):
        # Dos canjes que compiten por el mismo saldo solo pueden confirmar uno de los descuentos.
        with self.app.app_context():
            origen = preparar_repostaje(6, "cliente1.demo", "ORIGEN", "2026-10-25", "1000")
            confirmar_repostaje(6, origen)
            segundo = preparar_repostaje(6, "cliente2.demo", "SEGUNDO", "2026-10-25", "20")
            solicitud1 = solicitar_canje(1, 1, "8")
            solicitud2 = solicitar_canje(2, segundo, "8")
        resultados = self.ejecutar_dos(confirmar_repostaje, (6, 1, solicitud1, "1"),
                                       confirmar_repostaje, (6, segundo, solicitud2, "1"))
        self.assertEqual(sorted(resultados), ["completada", "rechazada"])
        with self.app.app_context():
            with db.engine.connect() as conexion:
                self.assertEqual(consultar_uno(conexion, "SELECT saldo_centimos FROM grupos WHERE id=1")["saldo_centimos"], 200)
                solicitudes = consultar_lista(conexion, "SELECT estado FROM solicitudes_canje ORDER BY estado")
                self.assertEqual(len(solicitudes), 2)
                self.assertEqual(solicitudes[0]["estado"], "CONFIRMADA")
                self.assertEqual(solicitudes[1]["estado"], "PENDIENTE")
                self.assertEqual(consultar_uno(conexion, "SELECT coincide FROM conciliacion WHERE grupo_id=1")["coincide"], 1)

    def test_dos_invitaciones_no_crean_dos_pertenencias(self):
        # Si una cuenta acepta dos invitaciones a la vez, queda activa una sola pertenencia.
        with self.app.app_context():
            creador = registrar_cliente("otro.grupo", "ClaveFicticia123!")
            crear_grupo(creador)
            primera = invitar_cliente(1, "sin.grupo.demo")
            segunda = invitar_cliente(creador, "sin.grupo.demo")
        resultados = self.ejecutar_dos(aceptar_invitacion, (8, primera), aceptar_invitacion, (8, segunda))
        self.assertEqual(sorted(resultados), ["completada", "rechazada"])
        with self.app.app_context():
            with db.engine.connect() as conexion:
                pertenencias = consultar_lista(conexion, "SELECT * FROM pertenencias WHERE usuario_id=8 AND hasta IS NULL")
                self.assertEqual(len(pertenencias), 1)

    def test_publicar_y_primera_confirmacion_respetan_el_bloqueo(self):
        # Si la publicación y el primer repostaje coinciden, el ticket usa la configuración que queda bloqueada.
        resultados = self.ejecutar_dos(publicar_condiciones,
                                       (7, "2", ["1000", "2500", "5000"], ["10", "30", "60"]),
                                       confirmar_repostaje, (6, 1))
        self.assertIn("completada", resultados)
        with self.app.app_context():
            with db.engine.connect() as conexion:
                programa = consultar_uno(conexion, "SELECT * FROM programas WHERE id=1")
                repostaje = consultar_uno(conexion, "SELECT * FROM repostajes WHERE preparado_id=1")
                self.assertIsNotNone(programa["bloqueado_en"])
                self.assertEqual(repostaje["configuracion_id"], programa["configuracion_actual_id"])
                self.assertIn(repostaje["puntos"], [60, 120])
            with self.assertRaises(ValueError):
                publicar_condiciones(7, "3", ["1000", "2500", "5000"], ["10", "30", "60"])

    def confirmar_http(self, barrera, cliente, preparado, token):
        barrera.wait(timeout=10)
        respuesta = cliente.post("/estacion/repostajes/" + str(preparado),
                                  data={"revision": "1", "csrf_token": token}, follow_redirects=True)
        if "Operación confirmada" in respuesta.text:
            return "completada"
        return "rechazada"

    def test_canjes_simultaneos_por_http_con_sesiones_independientes(self):
        # Dos sesiones de estación intentan confirmar canjes a la vez. Solo se aplica uno.
        with self.app.app_context():
            origen = preparar_repostaje(6, "cliente1.demo", "ORIGEN-HTTP", "2026-10-25", "1000")
            confirmar_repostaje(6, origen)
            segundo = preparar_repostaje(6, "cliente2.demo", "OTRO-HTTP", "2026-10-25", "20")
            solicitar_canje(1, 1, "8")
            solicitar_canje(2, segundo, "8")
        clientes = [self.app.test_client(), self.app.test_client()]
        tokens = []
        for numero, cliente in enumerate(clientes):
            enviar_formulario(cliente, "/entrar", {"identificador": "estacion.demo", "password": "ClaveFicticia123!"})
            preparado = 1
            if numero == 1:
                preparado = segundo
            pagina = cliente.get("/estacion/repostajes/" + str(preparado))
            coincidencia = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', pagina.text)
            tokens.append(coincidencia.group(1))
        barrera = Barrier(2)
        with ThreadPoolExecutor(max_workers=2) as trabajadores:
            primera = trabajadores.submit(self.confirmar_http, barrera, clientes[0], 1, tokens[0])
            segunda = trabajadores.submit(self.confirmar_http, barrera, clientes[1], segundo, tokens[1])
            resultados = [primera.result(timeout=15), segunda.result(timeout=15)]
        self.assertEqual(sorted(resultados), ["completada", "rechazada"])
        with self.app.app_context():
            with db.engine.connect() as conexion:
                self.assertEqual(consultar_uno(conexion, "SELECT saldo_centimos FROM grupos WHERE id=1")["saldo_centimos"], 200)
