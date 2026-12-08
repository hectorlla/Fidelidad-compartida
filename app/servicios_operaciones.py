# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Preparación, solicitud y confirmación sin escrituras parciales."""

from app.datos import consultar_lista, consultar_uno, ejecutar
from app.extensiones import db
from app.seguridad import exigir_rol
from app.servicios_grupos import obtener_pertenencia
from app.validaciones import comprobar_fecha, convertir_centimos, normalizar_referencia


def preparar_repostaje(usuario_id, cliente, referencia, fecha, importe):
    referencia = normalizar_referencia(referencia)
    fecha = comprobar_fecha(fecha)
    total = convertir_centimos(importe)
    with db.engine.connect().execution_options(escritura=True) as conexion:
        with conexion.begin():
            exigir_rol(conexion, usuario_id, "ESTACION")
            cuenta = consultar_uno(conexion, "SELECT id FROM usuarios WHERE identificador=:nombre AND activo=1",
                                   {"nombre": cliente.strip().lower()})
            if cuenta is None:
                raise ValueError("No encontramos esa cuenta de cliente")
            grupo = obtener_pertenencia(conexion, cuenta["id"])
            previo = consultar_uno(conexion, "SELECT id FROM repostajes_preparados WHERE programa_id=1 AND referencia=:ref",
                                   {"ref": referencia})
            if previo:
                raise ValueError("La referencia ya está preparada o confirmada. Consulta su estado")
            # El ticket queda disponible para revisar o solicitar un canje. Los puntos se calculan al confirmar.
            resultado = ejecutar(conexion, """INSERT INTO repostajes_preparados
                                 (programa_id,grupo_id,cliente_id,pertenencia_id,referencia,
                                  fecha_repostaje,total_centimos,preparado_por)
                                 VALUES (1,:grupo,:cliente,:pertenencia,:ref,:fecha,:total,:estacion)""",
                                 {"grupo": grupo["grupo_id"], "cliente": cuenta["id"],
                                  "pertenencia": grupo["pertenencia_id"], "ref": referencia,
                                  "fecha": fecha, "total": total, "estacion": usuario_id})
            return resultado.lastrowid


def obtener_preparado(conexion, preparado_id):
    preparado = consultar_uno(conexion, "SELECT * FROM repostajes_preparados WHERE id=:id AND programa_id=1",
                              {"id": preparado_id})
    if preparado is None:
        raise PermissionError("El repostaje no está disponible")
    return preparado


def comprobar_descuento(grupo, preparado, descuento):
    if descuento > preparado["total_centimos"]:
        raise ValueError("El descuento supera el importe del repostaje")
    if descuento > grupo["saldo_centimos"]:
        raise ValueError("El saldo vigente no cubre el descuento solicitado")


def solicitar_canje(usuario_id, preparado_id, importe):
    descuento = convertir_centimos(importe)
    with db.engine.connect().execution_options(escritura=True) as conexion:
        with conexion.begin():
            grupo = obtener_pertenencia(conexion, usuario_id)
            preparado = obtener_preparado(conexion, preparado_id)
            if preparado["cliente_id"] != usuario_id or preparado["grupo_id"] != grupo["grupo_id"]:
                raise PermissionError("Solo puedes solicitar saldo para un repostaje propio")
            confirmado = consultar_uno(conexion, "SELECT id FROM repostajes WHERE preparado_id=:id", {"id": preparado_id})
            if confirmado:
                raise ValueError("El repostaje ya está confirmado")
            previa = consultar_uno(conexion, "SELECT id FROM solicitudes_canje WHERE preparado_id=:id", {"id": preparado_id})
            if previa:
                raise ValueError("Ya existe una solicitud para ese repostaje. Puedes corregirla mientras esté pendiente")
            comprobar_descuento(grupo, preparado, descuento)
            # La solicitud guarda el descuento pedido. El saldo sigue disponible hasta la confirmación.
            parametros = dict(preparado)
            parametros["descuento"] = descuento
            resultado = ejecutar(conexion, """INSERT INTO solicitudes_canje
                                 (preparado_id,programa_id,grupo_id,cliente_id,pertenencia_id,
                                  referencia,fecha_repostaje,total_centimos,descuento_centimos)
                                 VALUES (:id,:programa_id,:grupo_id,:cliente_id,:pertenencia_id,
                                         :referencia,:fecha_repostaje,:total_centimos,:descuento)""", parametros)
            return resultado.lastrowid


def corregir_solicitud(usuario_id, solicitud_id, revision, importe):
    descuento = convertir_centimos(importe)
    with db.engine.connect().execution_options(escritura=True) as conexion:
        with conexion.begin():
            grupo = obtener_pertenencia(conexion, usuario_id)
            solicitud = consultar_uno(conexion, "SELECT * FROM solicitudes_canje WHERE id=:id", {"id": solicitud_id})
            if solicitud is None or solicitud["cliente_id"] != usuario_id or solicitud["grupo_id"] != grupo["grupo_id"]:
                raise PermissionError("La solicitud no corresponde a esta cuenta")
            if solicitud["estado"] != "PENDIENTE":
                raise ValueError("La solicitud ya está confirmada")
            # La revisión evita guardar una corrección sobre un importe que ya ha cambiado.
            if str(solicitud["revision"]) != str(revision):
                raise ValueError("La solicitud ha cambiado. Vuelve a revisarla")
            comprobar_descuento(grupo, solicitud, descuento)
            ejecutar(conexion, """UPDATE solicitudes_canje SET descuento_centimos=:importe,
                     revision=revision+1,actualizada_en=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=:id""",
                     {"importe": descuento, "id": solicitud_id})


def calcular_recompensas(conexion, grupo_id, configuracion_id, puntos):
    return consultar_lista(conexion, """SELECT n.* FROM niveles n
                           WHERE n.configuracion_id=:configuracion AND n.umbral_puntos<=:puntos
                           AND NOT EXISTS (SELECT 1 FROM recompensas_concedidas r
                                           WHERE r.grupo_id=:grupo AND r.nivel_id=n.id)
                           ORDER BY n.orden""",
                           {"grupo": grupo_id, "configuracion": configuracion_id, "puntos": puntos})


def guardar_movimientos(conexion, repostaje_id, grupo_id, puntos, descuento, niveles):
    # El disparador de movimientos es el único que modifica el resumen del grupo.
    parametros = {"repostaje": repostaje_id, "grupo": grupo_id, "puntos": puntos, "importe": -descuento}
    if descuento:
        ejecutar(conexion, """INSERT INTO movimientos (repostaje_id,grupo_id,tipo,delta_puntos,delta_centimos)
                 VALUES (:repostaje,:grupo,'CANJE',0,:importe)""", parametros)
    ejecutar(conexion, """INSERT INTO movimientos (repostaje_id,grupo_id,tipo,delta_puntos,delta_centimos)
             VALUES (:repostaje,:grupo,'APORTACION',:puntos,0)""", parametros)
    recompensa = 0
    for nivel in niveles:
        recompensa += nivel["recompensa_centimos"]
    if recompensa:
        parametros["importe"] = recompensa
        movimiento = ejecutar(conexion, """INSERT INTO movimientos (repostaje_id,grupo_id,tipo,delta_puntos,delta_centimos)
                              VALUES (:repostaje,:grupo,'RECOMPENSA',0,:importe)""", parametros)
        for nivel in niveles:
            ejecutar(conexion, """INSERT INTO recompensas_concedidas (grupo_id,nivel_id,movimiento_id,importe_centimos)
                     VALUES (:grupo,:nivel,:movimiento,:importe)""",
                     {"grupo": grupo_id, "nivel": nivel["id"], "movimiento": movimiento.lastrowid,
                      "importe": nivel["recompensa_centimos"]})
    return recompensa


def revisar_solicitud(conexion, preparado_id, solicitud_id, revision):
    solicitud = consultar_uno(conexion, "SELECT * FROM solicitudes_canje WHERE preparado_id=:id", {"id": preparado_id})
    if solicitud_id is None:
        if solicitud:
            raise ValueError("Hay una solicitud de canje. Debe revisarse antes de confirmar")
        return None
    if solicitud is None or solicitud["id"] != solicitud_id:
        raise ValueError("La solicitud no está disponible para este repostaje")
    if solicitud["estado"] != "PENDIENTE":
        raise ValueError("La solicitud ya está confirmada")
    if str(solicitud["revision"]) != str(revision):
        raise ValueError("La solicitud ha cambiado. Revisa la versión actual antes de confirmar")
    return solicitud


def confirmar_repostaje(usuario_id, preparado_id, solicitud_id=None, revision=None):
    # El repostaje, los movimientos y el estado del canje se guardan en la misma transacción.
    with db.engine.connect().execution_options(escritura=True) as conexion:
        with conexion.begin():
            exigir_rol(conexion, usuario_id, "ESTACION")
            preparado = obtener_preparado(conexion, preparado_id)
            grupo = obtener_pertenencia(conexion, preparado["cliente_id"])
            if grupo["pertenencia_id"] != preparado["pertenencia_id"]:
                raise ValueError("La pertenencia del cliente ya no coincide con el repostaje")
            previo = consultar_uno(conexion, "SELECT id FROM repostajes WHERE preparado_id=:id", {"id": preparado_id})
            if previo:
                raise ValueError("La operación ya está confirmada. No se aplicará otra vez")
            configuracion = consultar_uno(conexion, """SELECT c.* FROM programas p
                                          JOIN configuraciones c ON c.id=p.configuracion_actual_id
                                          WHERE p.id=1 AND c.publicado_en IS NOT NULL""")
            if configuracion is None:
                raise ValueError("La administración debe publicar las condiciones antes de confirmar")
            solicitud = revisar_solicitud(conexion, preparado_id, solicitud_id, revision)
            descuento = 0
            if solicitud:
                descuento = solicitud["descuento_centimos"]
                comprobar_descuento(grupo, preparado, descuento)
            # Solo cuentan los euros completos pagados después del descuento.
            puntos = ((preparado["total_centimos"] - descuento) // 100) * configuracion["puntos_por_euro"]
            niveles = calcular_recompensas(conexion, grupo["grupo_id"], configuracion["id"], grupo["puntos"] + puntos)
            parametros = dict(preparado)
            parametros.update({"configuracion": configuracion["id"], "tasa": configuracion["puntos_por_euro"],
                                "puntos": puntos, "descuento": descuento, "solicitud": solicitud_id, "estacion": usuario_id})
            resultado = ejecutar(conexion, """INSERT INTO repostajes
                                 (preparado_id,programa_id,grupo_id,cliente_id,pertenencia_id,referencia,fecha_repostaje,
                                  total_centimos,configuracion_id,puntos_por_euro,puntos,descuento_centimos,solicitud_id,confirmado_por)
                                 VALUES (:id,:programa_id,:grupo_id,:cliente_id,:pertenencia_id,:referencia,:fecha_repostaje,
                                         :total_centimos,:configuracion,:tasa,:puntos,:descuento,:solicitud,:estacion)""", parametros)
            recompensa = guardar_movimientos(conexion, resultado.lastrowid, grupo["grupo_id"], puntos, descuento, niveles)
            if solicitud:
                ejecutar(conexion, """UPDATE solicitudes_canje SET estado='CONFIRMADA',
                         actualizada_en=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=:id""", {"id": solicitud_id})
            return {"id": resultado.lastrowid, "puntos": puntos, "recompensa": recompensa,
                    "saldo": grupo["saldo_centimos"] - descuento + recompensa}
