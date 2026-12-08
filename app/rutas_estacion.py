# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""La estación prepara tickets y confirma las operaciones después de revisarlas."""

from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from flask_wtf import FlaskForm

from app.consultas import historial_autorizado
from app.datos import consultar_lista, consultar_uno
from app.extensiones import db
from app.formularios import FormularioRepostaje
from app.seguridad import exigir_rol
from app.servicios_operaciones import confirmar_repostaje, obtener_preparado, preparar_repostaje

estacion = Blueprint("estacion", __name__, url_prefix="/estacion")


@estacion.get("/operaciones")
@login_required
def operaciones():
    with db.engine.connect() as conexion:
        exigir_rol(conexion, int(current_user.id), "ESTACION")
        # Incluir también los tickets que todavía no tienen solicitud o confirmación.
        preparados = consultar_lista(conexion, """SELECT p.*,u.identificador,r.id AS confirmado,
                                     s.descuento_centimos,s.estado FROM repostajes_preparados p
                                     JOIN usuarios u ON u.id=p.cliente_id
                                     LEFT JOIN repostajes r ON r.preparado_id=p.id
                                     LEFT JOIN solicitudes_canje s ON s.preparado_id=p.id
                                     WHERE p.programa_id=1 ORDER BY p.id DESC""")
        pendientes = consultar_uno(conexion, "SELECT COUNT(*) AS n FROM solicitudes_canje WHERE programa_id=1 AND estado='PENDIENTE'")
    return render_template("estacion.html", preparados=preparados, pendientes=pendientes["n"])


@estacion.route("/nuevo", methods=["GET", "POST"])
@login_required
def nuevo():
    with db.engine.connect() as conexion:
        exigir_rol(conexion, int(current_user.id), "ESTACION")
    formulario = FormularioRepostaje()
    error = None
    if request.method == "GET":
        formulario.fecha.data = date.today().isoformat()
    if formulario.validate_on_submit():
        try:
            preparado_id = preparar_repostaje(int(current_user.id), formulario.cliente.data,
                                              formulario.referencia.data, formulario.fecha.data, formulario.importe.data)
            flash("Repostaje preparado. Todavía no se han generado puntos ni cambiado el saldo.", "exito")
            return redirect(url_for("estacion.revisar", preparado_id=preparado_id))
        except ValueError as fallo:
            error = str(fallo)
    return render_template("formulario.html", titulo="Registrar un repostaje", formulario=formulario,
                           texto="Prepara el ticket para revisarlo y confirmarlo o para que su cliente solicite saldo.",
                           accion="Preparar y revisar", error=error)


@estacion.route("/repostajes/<int:preparado_id>", methods=["GET", "POST"])
@login_required
def revisar(preparado_id):
    formulario = FlaskForm()
    error = None
    with db.engine.connect() as conexion:
        exigir_rol(conexion, int(current_user.id), "ESTACION")
        preparado = obtener_preparado(conexion, preparado_id)
        solicitud = consultar_uno(conexion, "SELECT * FROM solicitudes_canje WHERE preparado_id=:id", {"id": preparado_id})
        confirmado = consultar_uno(conexion, "SELECT * FROM repostajes WHERE preparado_id=:id", {"id": preparado_id})
        grupo = consultar_uno(conexion, "SELECT * FROM grupos WHERE id=:id", {"id": preparado["grupo_id"]})
    if formulario.validate_on_submit():
        try:
            solicitud_id = None
            if solicitud:
                solicitud_id = solicitud["id"]
            # El servicio comprueba de nuevo el saldo y la revisión dentro de la transacción.
            resultado = confirmar_repostaje(int(current_user.id), preparado_id, solicitud_id, request.form.get("revision"))
            flash("Operación confirmada. Se añadieron " + str(resultado["puntos"]) + " puntos.", "exito")
            return redirect(url_for("estacion.revisar", preparado_id=preparado_id))
        except ValueError as fallo:
            error = str(fallo)
    return render_template("revisar.html", formulario=formulario, preparado=preparado,
                           solicitud=solicitud, confirmado=confirmado, grupo=grupo, error=error)


@estacion.get("/historial")
@login_required
def historial():
    with db.engine.connect() as conexion:
        filas = historial_autorizado(conexion, int(current_user.id), estacion=True)
    return render_template("historial.html", movimientos=filas, solicitudes=[], titulo="Historial de operaciones")
