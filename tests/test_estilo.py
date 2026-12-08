# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Comprobar que el control de sencillez detecta ejemplos excluidos."""

import unittest

from comprobar_estilo import comprobar_texto


class PruebasEstilo(unittest.TestCase):
    def test_acepta_bucle_y_condicion_normales(self):
        # El control de estilo admite bucles y condiciones escritos como instrucciones.
        codigo = "for numero in range(3):\n    if numero > 0:\n        print(numero)\n"
        self.assertEqual(comprobar_texto(codigo, "ejemplo.py"), [])

    def test_detecta_construcciones_excluidas(self):
        # El control de estilo detecta cada construcción que el proyecto evita.
        ejemplos = [
            "resultado = [numero for numero in range(3)]",
            "resultado = lambda numero: numero + 1",
            "resultado = 1 if condicion else 0",
            "async def tarea():\n    pass",
        ]
        for codigo in ejemplos:
            with self.subTest(codigo=codigo):
                self.assertTrue(comprobar_texto(codigo, "ejemplo.py"))

    def test_no_confunde_texto_con_codigo(self):
        # Una palabra dentro de una cadena no activa el control de construcciones.
        codigo = 'mensaje = "lambda y [x for x in datos] son texto"'
        self.assertEqual(comprobar_texto(codigo, "ejemplo.py"), [])
