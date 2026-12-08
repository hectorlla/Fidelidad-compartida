# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Ejecutar las comprobaciones desde cualquier carpeta con el Python elegido."""

import subprocess
import sys
from pathlib import Path


def verificar():
    raiz = Path(__file__).resolve().parent
    # Usar el mismo Python para que las tres comprobaciones compartan el entorno.
    comandos = [
        [sys.executable, "comprobar_estilo.py"],
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        [sys.executable, "-m", "pip", "check"],
    ]
    for comando in comandos:
        resultado = subprocess.run(comando, cwd=raiz)
        if resultado.returncode != 0:
            return resultado.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(verificar())
