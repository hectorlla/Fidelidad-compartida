# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Revisar y publicar condiciones sin conceder permiso de estación."""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensiones import db
from app.formularios import FormularioPrograma
from app.seguridad import exigir_rol
from app.servicios_programa import obtener_condiciones, publicar_condiciones, validar_condiciones

admin = Blueprint("admin", __name__, url_prefix="/admin")


@admin.route("/programa", methods=["GET", "POST"])
@login_required
def programa():
    with db.engine.connect() as conexion:
        exigir_rol(conexion, int(current_user.id), "ADMIN")
        vigente, niveles_vigentes = obtener_condiciones(conexion)
    formulario = FormularioPrograma()
    error = None
    revision = None
    if request.method == "GET" and niveles_vigentes:
        formulario.tasa.data = str(vigente["puntos_por_euro"])
        campos = [(formulario.umbral1, formulario.recompensa1),
                  (formulario.umbral2, formulario.recompensa2),
                  (formulario.umbral3, formulario.recompensa3)]
        for posicion in range(3):
            campos[posicion][0].data = str(niveles_vigentes[posicion]["umbral_puntos"])
            centimos = niveles_vigentes[posicion]["recompensa_centimos"]
            campos[posicion][1].data = str(centimos // 100) + "." + str(centimos % 100).zfill(2)
    if formulario.validate_on_submit():
        umbrales = [formulario.umbral1.data, formulario.umbral2.data, formulario.umbral3.data]
        recompensas = [formulario.recompensa1.data, formulario.recompensa2.data, formulario.recompensa3.data]
        try:
            # La revisión muestra los importes acumulados. La publicación guarda las condiciones.
            revision = validar_condiciones(formulario.tasa.data, umbrales, recompensas)
            if request.form.get("accion") == "publicar":
                publicar_condiciones(int(current_user.id), formulario.tasa.data, umbrales, recompensas)
                flash("Condiciones publicadas. Se bloquearán al confirmar el primer repostaje.", "exito")
                return redirect(url_for("admin.programa"))
        except ValueError as fallo:
            error = str(fallo)
            revision = None
    acumuladas = []
    if revision:
        total = 0
        for nivel in revision[1]:
            total += nivel["recompensa"]
            acumuladas.append(total)
    return render_template("programa.html", formulario=formulario, error=error, revision=revision,
                           programa=vigente, niveles=niveles_vigentes, acumuladas=acumuladas)
