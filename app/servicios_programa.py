# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Publicar tres niveles antes del primer repostaje confirmado."""

from app.datos import consultar_lista, consultar_uno, ejecutar
from app.extensiones import db
from app.seguridad import exigir_rol
from app.validaciones import convertir_centimos, entero_positivo


def validar_condiciones(tasa, umbrales, recompensas):
    puntos_por_euro = entero_positivo(tasa, 1000)
    if len(umbrales) != 3 or len(recompensas) != 3:
        raise ValueError("Se requieren tres niveles")
    niveles = []
    anterior = 0
    for posicion in range(3):
        umbral = entero_positivo(umbrales[posicion], 1_000_000_000_000)
        recompensa = convertir_centimos(recompensas[posicion])
        if umbral <= anterior:
            raise ValueError("Los umbrales deben ser distintos y estar ordenados de menor a mayor")
        niveles.append({"orden": posicion + 1, "umbral": umbral, "recompensa": recompensa})
        anterior = umbral
    return puntos_por_euro, niveles


def publicar_condiciones(usuario_id, tasa, umbrales, recompensas):
    puntos_por_euro, niveles = validar_condiciones(tasa, umbrales, recompensas)
    with db.engine.connect().execution_options(escritura=True) as conexion:
        with conexion.begin():
            exigir_rol(conexion, usuario_id, "ADMIN")
            programa = consultar_uno(conexion, "SELECT * FROM programas WHERE id=1")
            if programa["bloqueado_en"] is not None:
                raise ValueError("Las condiciones están bloqueadas por el primer repostaje confirmado")
            # Cada publicación guarda una versión con sus tres niveles y la convierte en la vigente.
            version = consultar_uno(conexion, "SELECT COALESCE(MAX(version),0)+1 AS siguiente FROM configuraciones WHERE programa_id=1")
            resultado = ejecutar(conexion, """INSERT INTO configuraciones (programa_id,version,puntos_por_euro)
                                 VALUES (1,:version,:tasa)""",
                                 {"version": version["siguiente"], "tasa": puntos_por_euro})
            configuracion = resultado.lastrowid
            for nivel in niveles:
                parametros = dict(nivel)
                parametros["configuracion"] = configuracion
                ejecutar(conexion, """INSERT INTO niveles (configuracion_id,orden,umbral_puntos,recompensa_centimos)
                         VALUES (:configuracion,:orden,:umbral,:recompensa)""", parametros)
            ejecutar(conexion, """UPDATE configuraciones SET publicado_en=strftime('%Y-%m-%dT%H:%M:%fZ','now'),
                     publicado_por=:usuario WHERE id=:id""", {"usuario": usuario_id, "id": configuracion})
            ejecutar(conexion, "UPDATE programas SET configuracion_actual_id=:id WHERE id=1", {"id": configuracion})


def obtener_condiciones(conexion):
    programa = consultar_uno(conexion, """SELECT p.*,c.puntos_por_euro,c.version FROM programas p
                             LEFT JOIN configuraciones c ON c.id=p.configuracion_actual_id WHERE p.id=1""")
    niveles = consultar_lista(conexion, "SELECT * FROM niveles WHERE configuracion_id=:id ORDER BY orden",
                              {"id": programa["configuracion_actual_id"]})
    return programa, niveles
