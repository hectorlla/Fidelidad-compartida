# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Consultas de lecturas autorizadas, con puntos y euros separados."""

from app.datos import consultar_lista
from app.servicios_grupos import obtener_pertenencia
from app.seguridad import exigir_rol


def preparados_cliente(conexion, usuario_id):
    grupo = obtener_pertenencia(conexion, usuario_id)
    # Mostrar solo tickets propios que aún pueden dar lugar a una solicitud de canje.
    return consultar_lista(conexion, """SELECT p.* FROM repostajes_preparados p
                           WHERE p.cliente_id=:cliente AND p.grupo_id=:grupo
                           AND NOT EXISTS (SELECT 1 FROM repostajes r WHERE r.preparado_id=p.id)
                           AND NOT EXISTS (SELECT 1 FROM solicitudes_canje s WHERE s.preparado_id=p.id)
                           ORDER BY p.id DESC""", {"cliente": usuario_id, "grupo": grupo["grupo_id"]})


def solicitudes_cliente(conexion, usuario_id):
    grupo = obtener_pertenencia(conexion, usuario_id, obligatoria=False)
    if grupo is None:
        return []
    return consultar_lista(conexion, """SELECT * FROM solicitudes_canje
                           WHERE cliente_id=:cliente AND grupo_id=:grupo ORDER BY id DESC""",
                           {"cliente": usuario_id, "grupo": grupo["grupo_id"]})


def historial_autorizado(conexion, usuario_id, estacion=False):
    parametros = {}
    sentencia = """SELECT h.*,u.identificador,r.total_centimos,r.descuento_centimos,r.programa_id
                   FROM historial h JOIN usuarios u ON u.id=h.cliente_id
                   JOIN repostajes r ON r.id=h.repostaje_id WHERE r.programa_id=1"""
    # La estación consulta el programa completo. Cada cliente consulta su grupo.
    if estacion:
        exigir_rol(conexion, usuario_id, "ESTACION")
    else:
        grupo = obtener_pertenencia(conexion, usuario_id, obligatoria=False)
        if grupo is None:
            return []
        sentencia += " AND h.grupo_id=:grupo"
        parametros["grupo"] = grupo["grupo_id"]
    sentencia += " ORDER BY h.id"
    filas = consultar_lista(conexion, sentencia, parametros)
    acumulados = {}
    por_repostaje = {}
    movimientos = []
    # Recorrer los movimientos en orden para recuperar el saldo antes y después de cada repostaje.
    for fila in filas:
        grupo_id = fila["grupo_id"]
        if grupo_id not in acumulados:
            acumulados[grupo_id] = {"puntos": 0, "saldo": 0}
        anterior = acumulados[grupo_id]
        repostaje_id = fila["repostaje_id"]
        if repostaje_id not in por_repostaje:
            movimiento = dict(fila)
            movimiento["saldo_antes"] = anterior["saldo"]
            movimiento["puntos_antes"] = anterior["puntos"]
            movimiento["delta_puntos"] = 0
            movimiento["recompensa_centimos"] = 0
            por_repostaje[repostaje_id] = movimiento
            movimientos.append(movimiento)
        movimiento = por_repostaje[repostaje_id]
        anterior["saldo"] += fila["delta_centimos"]
        anterior["puntos"] += fila["delta_puntos"]
        movimiento["saldo_despues"] = anterior["saldo"]
        movimiento["puntos_despues"] = anterior["puntos"]
        movimiento["delta_puntos"] += fila["delta_puntos"]
        if fila["tipo"] == "RECOMPENSA":
            movimiento["recompensa_centimos"] += fila["delta_centimos"]
    movimientos.reverse()
    return movimientos
