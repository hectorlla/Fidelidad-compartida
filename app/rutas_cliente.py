# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Primeros recorridos de cliente, con pertenencia obtenida desde la sesión."""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from flask_wtf import FlaskForm

from app.datos import consultar_lista
from app.extensiones import db
from app.formularios import FormularioCanje, FormularioCorreccion, FormularioInvitacion
from app.seguridad import exigir_rol
from app.servicios_grupos import aceptar_invitacion, crear_grupo, invitar_cliente, obtener_pertenencia
from app.servicios_programa import obtener_condiciones
from app.consultas import historial_autorizado, preparados_cliente, solicitudes_cliente
from app.datos import consultar_uno
from app.servicios_operaciones import comprobar_descuento, corregir_solicitud, solicitar_canje
from app.validaciones import convertir_centimos, mostrar_euros

cliente = Blueprint("cliente", __name__, url_prefix="/cliente")


@cliente.get("/resumen")
@login_required
def resumen():
    with db.engine.connect() as conexion:
        # La pertenencia de la cuenta autenticada determina el grupo que puede consultar.
        grupo = obtener_pertenencia(conexion, int(current_user.id), obligatoria=False)
        programa, niveles = obtener_condiciones(conexion)
        miembros = []
        siguiente = None
        if grupo:
            if request.args.get("grupo_id") and request.args["grupo_id"] != str(grupo["grupo_id"]):
                raise PermissionError("El grupo no corresponde a esta cuenta")
            miembros = consultar_lista(conexion, "SELECT usuario_id FROM pertenencias WHERE grupo_id=:id AND hasta IS NULL",
                                       {"id": grupo["grupo_id"]})
            # Los niveles están ordenados. El primero que aún no se ha alcanzado es el siguiente.
            for nivel in niveles:
                if nivel["umbral_puntos"] > grupo["puntos"]:
                    siguiente = nivel
                    break
    return render_template("resumen.html", grupo=grupo, programa=programa, niveles=niveles, miembros=miembros, siguiente=siguiente)


@cliente.route("/crear-grupo", methods=["GET", "POST"])
@login_required
def nuevo_grupo():
    formulario = FlaskForm()
    error = None
    with db.engine.connect() as conexion:
        exigir_rol(conexion, int(current_user.id), "CLIENTE")
    if formulario.validate_on_submit():
        try:
            crear_grupo(int(current_user.id))
            flash("Grupo creado con cero puntos y cero euros de saldo", "exito")
            return redirect(url_for("cliente.resumen"))
        except ValueError as fallo:
            error = str(fallo)
    return render_template("formulario.html", titulo="Crear mi grupo", formulario=formulario,
                           texto="Serás el primer miembro. Cada persona puede tener un único grupo activo.",
                           accion="Confirmar creación", error=error)


@cliente.get("/grupo")
@login_required
def grupo():
    with db.engine.connect() as conexion:
        pertenencia = obtener_pertenencia(conexion, int(current_user.id), obligatoria=False)
        miembros = []
        if pertenencia:
            miembros = consultar_lista(conexion, """SELECT u.identificador FROM pertenencias p
                                       JOIN usuarios u ON u.id=p.usuario_id
                                       WHERE p.grupo_id=:id AND p.hasta IS NULL ORDER BY u.id""",
                                       {"id": pertenencia["grupo_id"]})
    return render_template("grupo.html", grupo=pertenencia, miembros=miembros)


@cliente.route("/invitar", methods=["GET", "POST"])
@login_required
def invitar():
    formulario = FormularioInvitacion()
    error = None
    with db.engine.connect() as conexion:
        exigir_rol(conexion, int(current_user.id), "CLIENTE")
    if formulario.validate_on_submit():
        try:
            invitar_cliente(int(current_user.id), formulario.identificador.data)
            flash("Invitación enviada. La otra cuenta decidirá si se incorpora.", "exito")
            return redirect(url_for("cliente.grupo"))
        except ValueError as fallo:
            error = str(fallo)
    return render_template("formulario.html", titulo="Invitar a un cliente", formulario=formulario,
                           texto="La persona debe tener una cuenta. Su grupo se comprobará cuando acepte.",
                           accion="Enviar invitación", error=error)


@cliente.get("/invitaciones")
@login_required
def invitaciones():
    with db.engine.connect() as conexion:
        exigir_rol(conexion, int(current_user.id), "CLIENTE")
        filas = consultar_lista(conexion, """SELECT i.*,g.nombre FROM invitaciones i JOIN grupos g ON g.id=i.grupo_id
                                 WHERE i.destinatario_id=:id ORDER BY i.id DESC""", {"id": int(current_user.id)})
    return render_template("invitaciones.html", invitaciones=filas)


@cliente.post("/invitaciones/<int:invitacion_id>/aceptar")
@login_required
def aceptar(invitacion_id):
    try:
        aceptar_invitacion(int(current_user.id), invitacion_id)
        flash("Invitación aceptada. Ya formas parte del grupo.", "exito")
    except ValueError as fallo:
        flash(str(fallo), "error")
    return redirect(url_for("cliente.invitaciones"))


@cliente.get("/historial")
@login_required
def historial():
    with db.engine.connect() as conexion:
        movimientos = historial_autorizado(conexion, int(current_user.id))
        solicitudes = solicitudes_cliente(conexion, int(current_user.id))
    return render_template("historial.html", movimientos=movimientos, solicitudes=solicitudes, titulo="Historial del grupo")


@cliente.route("/canje", methods=["GET", "POST"])
@login_required
def canje():
    formulario = FormularioCanje()
    error = None
    revision = None
    with db.engine.connect() as conexion:
        exigir_rol(conexion, int(current_user.id), "CLIENTE")
        grupo = obtener_pertenencia(conexion, int(current_user.id), obligatoria=False)
        filas = []
        if grupo:
            filas = preparados_cliente(conexion, int(current_user.id))
    # WTForms necesita conocer los tickets válidos antes de comprobar el valor enviado.
    formulario.preparado.choices = []
    for fila in filas:
        etiqueta = fila["referencia"] + " · " + mostrar_euros(fila["total_centimos"])
        formulario.preparado.choices.append((fila["id"], etiqueta))
    if formulario.validate_on_submit():
        try:
            preparado = None
            for fila in filas:
                if fila["id"] == formulario.preparado.data:
                    preparado = fila
            if preparado is None:
                raise PermissionError("El repostaje no corresponde a esta cuenta")
            descuento = convertir_centimos(formulario.descuento.data)
            comprobar_descuento(grupo, preparado, descuento)
            revision = {"total": preparado["total_centimos"], "descuento": descuento,
                        "restante": preparado["total_centimos"] - descuento}
            # Revisar solo muestra el cálculo. Guardar crea una solicitud pendiente.
            if request.form.get("accion") == "guardar":
                solicitar_canje(int(current_user.id), formulario.preparado.data, formulario.descuento.data)
                flash("Solicitud pendiente. No se ha reservado ni descontado saldo.", "exito")
                return redirect(url_for("cliente.historial"))
        except ValueError as fallo:
            error = str(fallo)
    return render_template("canje.html", formulario=formulario, grupo=grupo, preparados=filas, error=error, revision=revision)


@cliente.route("/solicitudes/<int:solicitud_id>/corregir", methods=["GET", "POST"])
@login_required
def corregir(solicitud_id):
    formulario = FormularioCorreccion()
    error = None
    with db.engine.connect() as conexion:
        grupo = obtener_pertenencia(conexion, int(current_user.id))
        solicitud = consultar_uno(conexion, "SELECT * FROM solicitudes_canje WHERE id=:id", {"id": solicitud_id})
        if solicitud is None or solicitud["cliente_id"] != int(current_user.id) or solicitud["grupo_id"] != grupo["grupo_id"]:
            raise PermissionError("La solicitud no corresponde a esta cuenta")
    if request.method == "GET":
        # Recordar qué revisión se abrió para detectar cambios antes de guardar la corrección.
        formulario.revision.data = str(solicitud["revision"])
        formulario.descuento.data = str(solicitud["descuento_centimos"] // 100) + "." + str(solicitud["descuento_centimos"] % 100).zfill(2)
    formulario.referencia.data = solicitud["referencia"]
    formulario.importe.data = mostrar_euros(solicitud["total_centimos"])
    if formulario.validate_on_submit():
        try:
            corregir_solicitud(int(current_user.id), solicitud_id, formulario.revision.data, formulario.descuento.data)
            flash("Solicitud corregida. Sigue pendiente y no reserva saldo.", "exito")
            return redirect(url_for("cliente.historial"))
        except ValueError as fallo:
            error = str(fallo)
    return render_template("formulario.html", titulo="Corregir solicitud pendiente", formulario=formulario,
                           texto="Ticket " + solicitud["referencia"] + ". Solo se modifica el descuento solicitado.",
                           accion="Guardar corrección", error=error)
