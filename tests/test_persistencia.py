# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Pruebas de la migración real y de los datos ficticios."""

import tempfile
import unittest
from pathlib import Path

from flask_migrate import downgrade, upgrade
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash

from app import crear_app
from app.datos import consultar_uno, consultar_lista, ejecutar
from app.demostracion import cargar_demostracion
from app.extensiones import db


class PruebasPersistencia(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        ruta = Path(self.carpeta.name) / "producto.sqlite"
        self.app = crear_app({"TESTING": True, "SECRET_KEY": "pruebas",
                              "SQLALCHEMY_DATABASE_URI": "sqlite:///" + ruta.as_posix()})
        with self.app.app_context():
            upgrade()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.engine.dispose()
        self.carpeta.cleanup()

    def test_migracion_idempotente_e_integridad(self):
        # Ejecutar dos veces la migración conserva el esquema y la integridad de la base.
        with self.app.app_context():
            upgrade()
            with db.engine.connect() as conexion:
                tablas = consultar_lista(conexion, """SELECT name FROM sqlite_master
                                         WHERE type='table' AND name<>'alembic_version'""")
                vistas = consultar_lista(conexion, "SELECT name FROM sqlite_master WHERE type='view'")
                self.assertEqual(len(tablas), 14)
                self.assertEqual(len(vistas), 2)
                self.assertEqual(consultar_lista(conexion, "PRAGMA foreign_key_check"), [])
                self.assertEqual(consultar_uno(conexion, "PRAGMA integrity_check")["integrity_check"], "ok")

    def test_demo_guarda_cuentas_y_preparar_no_cambia_saldo(self):
        # Los datos iniciales incluyen ocho cuentas y un ticket preparado. El grupo empieza con saldo y puntos en cero.
        with self.app.app_context():
            cargar_demostracion("ClaveFicticia123!")
            db.engine.dispose()
            with db.engine.connect() as conexion:
                cuenta = consultar_uno(conexion, "SELECT * FROM usuarios WHERE id=1")
                self.assertTrue(check_password_hash(cuenta["password_hash"], "ClaveFicticia123!"))
                grupo = consultar_uno(conexion, "SELECT * FROM grupos WHERE id=1")
                self.assertEqual(grupo["saldo_centimos"], 0)
                self.assertEqual(grupo["puntos"], 0)
                self.assertEqual(consultar_uno(conexion, "SELECT COUNT(*) AS n FROM movimientos")["n"], 0)
                self.assertEqual(consultar_uno(conexion, "SELECT COUNT(*) AS n FROM usuarios")["n"], 8)

    def test_repetir_demo_no_sustituye_datos(self):
        # Volver a cargar la demostración se rechaza si ya hay cuentas.
        with self.app.app_context():
            cargar_demostracion("ClaveFicticia123!")
            with self.assertRaises(ValueError):
                cargar_demostracion("OtraClaveFicticia!")

    def test_relaciones_y_origen_del_ticket(self):
        # La base rechaza un canje que atribuye el ticket original a otro cliente.
        with self.app.app_context():
            cargar_demostracion("ClaveFicticia123!")
            with self.assertRaises(IntegrityError):
                with db.engine.begin() as conexion:
                    ejecutar(conexion, """INSERT INTO solicitudes_canje
                             (preparado_id,programa_id,grupo_id,cliente_id,pertenencia_id,
                              referencia,fecha_repostaje,total_centimos,descuento_centimos)
                             VALUES (1,1,1,2,2,'DEMO-001','2026-10-25',6000,100)""")

    def test_migracion_se_revierte_solo_en_base_vacia(self):
        # La reversión completa se permite en una base vacía y se bloquea cuando ya hay cuentas.
        with self.app.app_context():
            downgrade(revision="base")
            upgrade()
            cargar_demostracion("ClaveFicticia123!")
            with self.assertRaises(ValueError):
                downgrade(revision="base")

    def test_turno_de_escritura_no_permite_dos_decisiones_simultaneas(self):
        # SQLite rechaza el segundo intento si se agota la espera por el turno de escritura.
        with self.app.app_context():
            primera = db.engine.connect().execution_options(escritura=True)
            segunda = db.engine.connect().execution_options(escritura=True)
            try:
                segunda.exec_driver_sql("PRAGMA busy_timeout=1")
                segunda.commit()
                primera.begin()
                from sqlalchemy.exc import OperationalError
                with self.assertRaises(OperationalError):
                    segunda.begin()
            finally:
                segunda.close()
                primera.close()
