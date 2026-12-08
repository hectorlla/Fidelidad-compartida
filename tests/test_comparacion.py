# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Reproducir la comparación de doce meses de la Tabla 3 con el producto."""

import tempfile
import unittest
from pathlib import Path

from flask_migrate import upgrade

from app import crear_app
from app.auditoria import comprobar_datos
from app.datos import consultar_uno
from app.demostracion import cargar_demostracion
from app.extensiones import db
from app.servicios_cuentas import registrar_cliente
from app.servicios_grupos import crear_grupo
from app.servicios_operaciones import confirmar_repostaje, preparar_repostaje
from app.servicios_programa import publicar_condiciones


class PruebaComparacion(unittest.TestCase):
    def test_cinco_personas_cien_puntos_por_mes_durante_doce_meses(self):
        # Comparar el mes de la primera recompensa y el saldo anual con puntos en común y por separado.
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "comparacion.sqlite"
            app = crear_app({"TESTING": True, "SECRET_KEY": "pruebas",
                             "SQLALCHEMY_DATABASE_URI": "sqlite:///" + ruta.as_posix()})
            with app.app_context():
                try:
                    upgrade()
                    cargar_demostracion("ClaveFicticia123!")
                    publicar_condiciones(7, "1", ["1000", "2500", "5000"], ["10", "30", "60"])
                    for numero in range(1, 6):
                        usuario = registrar_cliente("individual" + str(numero), "ClaveFicticia123!")
                        crear_grupo(usuario)
                    primer_mes_grupo = None
                    primer_mes_individual = None
                    for mes in range(1, 13):
                        fecha = "2026-" + str(mes).zfill(2) + "-15"
                        for numero in range(1, 6):
                            referencia = str(mes) + "-" + str(numero)
                            compartido = preparar_repostaje(6, "cliente" + str(numero) + ".demo", "G-" + referencia, fecha, "100")
                            confirmar_repostaje(6, compartido)
                            individual = preparar_repostaje(6, "individual" + str(numero), "I-" + referencia, fecha, "100")
                            confirmar_repostaje(6, individual)
                        with db.engine.connect() as conexion:
                            grupo = consultar_uno(conexion, "SELECT saldo_centimos FROM grupos WHERE id=1")
                            uno = consultar_uno(conexion, "SELECT saldo_centimos FROM grupos WHERE id=2")
                        if grupo["saldo_centimos"] > 0 and primer_mes_grupo is None:
                            primer_mes_grupo = mes
                        if uno["saldo_centimos"] > 0 and primer_mes_individual is None:
                            primer_mes_individual = mes
                    with db.engine.connect() as conexion:
                        grupo = consultar_uno(conexion, "SELECT puntos,saldo_centimos FROM grupos WHERE id=1")
                        individuales = consultar_uno(conexion, "SELECT SUM(puntos) AS puntos,SUM(saldo_centimos) AS saldo FROM grupos WHERE id<>1")
                        self.assertEqual(grupo["puntos"], 6000)
                        self.assertEqual(grupo["saldo_centimos"], 10000)
                        self.assertEqual(individuales["puntos"], 6000)
                        self.assertEqual(individuales["saldo"], 5000)
                        self.assertEqual(comprobar_datos(conexion), [])
                    self.assertEqual(primer_mes_grupo, 2)
                    self.assertEqual(primer_mes_individual, 10)
                finally:
                    db.session.remove()
                    db.engine.dispose()
