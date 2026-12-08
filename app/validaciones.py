# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Importes exactos, referencias e enteros expresados con pasos sencillos."""

import re
from datetime import date

MAXIMO_CENTIMOS = 1_000_000_000_000


def convertir_centimos(valor):
    if not isinstance(valor, str):
        raise ValueError("Introduce el importe como texto decimal")
    valor = valor.strip().replace(",", ".")
    if re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?", valor) is None:
        raise ValueError("El importe debe ser positivo y tener como máximo dos decimales")
    # Separar euros y decimales permite calcular los céntimos exactamente con enteros.
    partes = valor.split(".")
    euros = int(partes[0])
    decimales = "00"
    if len(partes) == 2:
        decimales = partes[1].ljust(2, "0")
    centimos = euros * 100 + int(decimales)
    if centimos <= 0 or centimos > MAXIMO_CENTIMOS:
        raise ValueError("El importe está fuera del rango admitido")
    return centimos


def normalizar_referencia(valor):
    referencia = valor.strip().upper()
    if not referencia or len(referencia) > 128:
        raise ValueError("La referencia debe tener entre 1 y 128 caracteres")
    return referencia


def comprobar_fecha(valor):
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", valor) is None:
        raise ValueError("La fecha debe tener el formato AAAA-MM-DD")
    try:
        date.fromisoformat(valor)
    except ValueError as error:
        raise ValueError("La fecha del repostaje no es válida") from error
    return valor


def entero_positivo(valor, maximo):
    texto = str(valor)
    if not texto.isascii() or not texto.isdigit() or len(texto) > 15:
        raise ValueError("Introduce un número entero positivo")
    numero = int(texto)
    if numero < 1 or numero > maximo:
        raise ValueError("El número está fuera del rango admitido")
    return numero


def mostrar_euros(centimos):
    signo = ""
    if centimos < 0:
        signo = "-"
        centimos = -centimos
    euros = centimos // 100
    resto = centimos % 100
    parte_entera = format(euros, ",").replace(",", ".")
    return f"{signo}{parte_entera},{resto:02d} €"


def mostrar_puntos(puntos):
    return format(puntos, ",").replace(",", ".")
