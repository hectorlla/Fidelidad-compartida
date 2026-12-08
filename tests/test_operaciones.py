# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Reglas de negocio contrastadas con saldos y movimientos reales."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from flask_migrate import upgrade

from app import crear_app
from app.datos import consultar_uno, consultar_lista, ejecutar
from app.demostracion import cargar_demostracion
from app.extensiones import db
from app.servicios_operaciones import confirmar_repostaje, corregir_solicitud, preparar_repostaje, solicitar_canje
from app.servicios_programa import publicar_condiciones
from app.validaciones import convertir_centimos
from app.auditoria import comprobar_datos


class PruebasOperaciones(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        ruta = Path(self.carpeta.name) / "operaciones.sqlite"
        self.app = crear_app({"TESTING": True, "SECRET_KEY": "pruebas",
                              "SQLALCHEMY_DATABASE_URI": "sqlite:///" + ruta.as_posix()})
        self.contexto = self.app.app_context()
        self.contexto.push()
        upgrade()
        cargar_demostracion("ClaveFicticia123!")
        publicar_condiciones(7, "1", ["1000", "2500", "5000"], ["10", "30", "60"])

    def tearDown(self):
        db.session.remove()
        db.engine.dispose()
        self.contexto.pop()
        self.carpeta.cleanup()

    def aportar(self, referencia, importe, cliente="cliente1.demo"):
        preparado = preparar_repostaje(6, cliente, referencia, "2026-10-25", importe)
        return confirmar_repostaje(6, preparado)

    def grupo(self):
        with db.engine.connect() as conexion:
            return consultar_uno(conexion, "SELECT * FROM grupos WHERE id=1")

    def test_ejemplo_4980_mas_canje_y_nivel_final(self):
        # El pago de 30 € suma 30 puntos y activa la última recompensa al superar 5.000 puntos.
        self.aportar("APORTACION", "4980")
        solicitud = solicitar_canje(1, 1, "30")
        resultado = confirmar_repostaje(6, 1, solicitud, "1")
        self.assertEqual(resultado["puntos"], 30)
        self.assertEqual(resultado["recompensa"], 6000)
        self.assertEqual(self.grupo()["puntos"], 5010)
        self.assertEqual(self.grupo()["saldo_centimos"], 7000)

    def test_varios_niveles_y_promocion_sin_reinicio(self):
        # Un repostaje puede activar varios niveles a la vez. El siguiente aporta puntos sin duplicar recompensas.
        resultado = self.aportar("VARIOS", "5030")
        self.assertEqual(resultado["recompensa"], 10000)
        resultado = self.aportar("POSTERIOR", "1020")
        self.assertEqual(resultado["recompensa"], 0)
        self.assertEqual(self.grupo()["puntos"], 6050)
        self.assertEqual(self.grupo()["saldo_centimos"], 10000)

    def test_pago_completo_con_saldo_no_suma_puntos(self):
        # Un repostaje cubierto por completo con saldo promocional genera cero puntos.
        self.aportar("ORIGEN", "5000")
        solicitud = solicitar_canje(1, 1, "60")
        resultado = confirmar_repostaje(6, 1, solicitud, "1")
        self.assertEqual(resultado["puntos"], 0)
        self.assertEqual(self.grupo()["saldo_centimos"], 4000)

    def test_referencia_y_confirmacion_repetidas(self):
        # La referencia normalizada identifica un solo ticket, que se puede confirmar una vez.
        with self.assertRaises(ValueError):
            preparar_repostaje(6, "cliente1.demo", " demo-001 ", "2026-10-25", "60")
        confirmar_repostaje(6, 1)
        with self.assertRaises(ValueError):
            confirmar_repostaje(6, 1)
        self.assertEqual(self.grupo()["puntos"], 60)

    def test_solicitud_no_reserva_y_correccion_controla_revision(self):
        # El saldo sigue disponible mientras el canje está pendiente. Solo se puede confirmar la revisión vigente.
        self.aportar("ORIGEN", "1000")
        solicitud = solicitar_canje(1, 1, "8")
        self.assertEqual(self.grupo()["saldo_centimos"], 1000)
        corregir_solicitud(1, solicitud, "1", "5")
        with self.assertRaises(ValueError):
            confirmar_repostaje(6, 1, solicitud, "1")
        confirmar_repostaje(6, 1, solicitud, "2")
        self.assertEqual(self.grupo()["saldo_centimos"], 500)

    def test_nueva_recompensa_no_financia_su_propio_canje(self):
        # El descuento se comprueba con el saldo disponible antes de conceder la nueva recompensa.
        self.aportar("ORIGEN", "4980")
        with self.assertRaises(ValueError):
            solicitar_canje(1, 1, "50")
        self.assertEqual(self.grupo()["saldo_centimos"], 4000)

    def test_fallo_revierte_repostaje_movimientos_y_bloqueo(self):
        # Un fallo al guardar movimientos revierte el repostaje y el bloqueo de las condiciones.
        with patch("app.servicios_operaciones.guardar_movimientos", side_effect=ValueError("Fallo provocado")):
            with self.assertRaises(ValueError):
                confirmar_repostaje(6, 1)
        with db.engine.connect() as conexion:
            self.assertEqual(consultar_uno(conexion, "SELECT COUNT(*) AS n FROM repostajes")["n"], 0)
            self.assertEqual(consultar_uno(conexion, "SELECT COUNT(*) AS n FROM movimientos")["n"], 0)
            self.assertIsNone(consultar_uno(conexion, "SELECT bloqueado_en FROM programas WHERE id=1")["bloqueado_en"])
        self.assertEqual(self.grupo()["puntos"], 0)

    def test_configuracion_bloqueada_y_permisos_distintos(self):
        # Administración publica y estación confirma. La primera confirmación bloquea las condiciones.
        with self.assertRaises(PermissionError):
            confirmar_repostaje(7, 1)
        with self.assertRaises(PermissionError):
            publicar_condiciones(6, "1", ["1000", "2500", "5000"], ["10", "30", "60"])
        confirmar_repostaje(6, 1)
        with self.assertRaises(ValueError):
            publicar_condiciones(7, "2", ["1000", "2500", "5000"], ["10", "30", "60"])

    def test_importes_exactos_y_rechazos(self):
        # Los céntimos se calculan con exactitud y se rechazan los importes fuera del formato o rango.
        self.assertEqual(convertir_centimos("49,99"), 4999)
        resultado = self.aportar("CENTIMOS", "49.99")
        self.assertEqual(resultado["puntos"], 49)
        for valor in ["0", "-1", "1.999", "NaN", "10000000000.01"]:
            with self.subTest(valor=valor):
                with self.assertRaises(ValueError):
                    convertir_centimos(valor)

    def test_conciliacion_y_origen_tras_reabrir(self):
        # El saldo y el origen de las tres recompensas se pueden comprobar después de reabrir la base.
        self.aportar("ORIGEN", "5030")
        db.engine.dispose()
        with db.engine.connect() as conexion:
            self.assertEqual(consultar_uno(conexion, "SELECT coincide FROM conciliacion WHERE grupo_id=1")["coincide"], 1)
            niveles = consultar_lista(conexion, "SELECT * FROM recompensas_concedidas WHERE grupo_id=1")
            self.assertEqual(len(niveles), 3)
            self.assertEqual(comprobar_datos(conexion), [])

    def test_limites_exactos_de_los_tres_niveles(self):
        # Comprobar el saldo justo antes, al alcanzar y después de superar los umbrales de puntos.
        casos = [("999", 999, 0), ("1", 1000, 1000),
                 ("1499", 2499, 1000), ("1", 2500, 4000),
                 ("2499", 4999, 4000), ("1", 5000, 10000), ("1", 5001, 10000)]
        for numero, caso in enumerate(casos):
            importe, puntos, saldo = caso
            self.aportar("LIMITE-" + str(numero), importe)
            self.assertEqual(self.grupo()["puntos"], puntos)
            self.assertEqual(self.grupo()["saldo_centimos"], saldo)

    def test_fallo_despues_del_descuento_revierte_toda_la_confirmacion(self):
        # Si falla la recompensa, se revierten los puntos y el descuento. El canje queda pendiente y se puede reintentar.
        self.aportar("ORIGEN", "4980")
        solicitud = solicitar_canje(1, 1, "30")

        def fallar_recompensa(conexion, sentencia, parametros=None):
            if "'RECOMPENSA'" in sentencia:
                raise ValueError("Fallo después de guardar descuento y puntos")
            return ejecutar(conexion, sentencia, parametros)

        with patch("app.servicios_operaciones.ejecutar", side_effect=fallar_recompensa):
            with self.assertRaises(ValueError):
                confirmar_repostaje(6, 1, solicitud, "1")
        self.assertEqual(self.grupo()["puntos"], 4980)
        self.assertEqual(self.grupo()["saldo_centimos"], 4000)
        with db.engine.connect() as conexion:
            self.assertEqual(consultar_uno(conexion, "SELECT estado FROM solicitudes_canje WHERE id=:id", {"id": solicitud})["estado"], "PENDIENTE")
            self.assertEqual(comprobar_datos(conexion), [])
        confirmar_repostaje(6, 1, solicitud, "1")
        self.assertEqual(self.grupo()["saldo_centimos"], 7000)
