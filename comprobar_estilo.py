# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Comprueba las reglas de estilo del proyecto en los archivos Python."""

import ast
from pathlib import Path


# ast permite reconocer instrucciones sin confundirlas con texto o comentarios.
TIPOS_EXCLUIDOS = (
    ast.ListComp,
    ast.SetComp,
    ast.DictComp,
    ast.GeneratorExp,
    ast.Lambda,
    ast.IfExp,
    ast.NamedExpr,
    ast.AsyncFunctionDef,
    ast.AsyncFor,
    ast.AsyncWith,
    ast.Await,
)


def comprobar_texto(texto, nombre):
    errores = []
    try:
        arbol = ast.parse(texto, filename=nombre)
    except SyntaxError as error:
        errores.append(f"{nombre}:{error.lineno}: sintaxis incorrecta")
        return errores

    for nodo in ast.walk(arbol):
        if isinstance(nodo, TIPOS_EXCLUIDOS):
            tipo = type(nodo).__name__
            errores.append(f"{nombre}:{nodo.lineno}: simplificar {tipo}")
    return errores


def comprobar_proyecto():
    raiz = Path(__file__).resolve().parent
    archivos = list(raiz.glob("*.py"))
    for carpeta in ("app", "tests", "migrations"):
        archivos.extend((raiz / carpeta).rglob("*.py"))

    errores = []
    for archivo in sorted(archivos):
        texto = archivo.read_text(encoding="utf-8")
        nombre = str(archivo.relative_to(raiz))
        errores.extend(comprobar_texto(texto, nombre))

    for error in errores:
        print(error)
    if errores:
        return 1
    print("Estilo comprobado. Falta valorar manualmente la claridad del código.")
    return 0


if __name__ == "__main__":
    raise SystemExit(comprobar_proyecto())
