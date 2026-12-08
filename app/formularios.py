# Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
"""Campos y mensajes de entrada. Las reglas se comprueban también en los servicios."""

from flask_wtf import FlaskForm
from wtforms import HiddenField, PasswordField, SelectField, StringField, SubmitField
from wtforms.validators import InputRequired, Length


class FormularioAcceso(FlaskForm):
    identificador = StringField("Identificador", validators=[InputRequired("Introduce el identificador"), Length(max=80)])
    password = PasswordField("Contraseña", validators=[InputRequired("Introduce la contraseña"), Length(max=200)])
    enviar = SubmitField("Entrar")


class FormularioRegistro(FlaskForm):
    identificador = StringField("Identificador", validators=[InputRequired("Introduce el identificador"), Length(max=80)])
    password = PasswordField("Contraseña", validators=[InputRequired("Introduce la contraseña"), Length(min=8, max=200, message="Usa entre 8 y 200 caracteres")])
    enviar = SubmitField("Crear cuenta")


class FormularioInvitacion(FlaskForm):
    identificador = StringField("Identificador del cliente", validators=[InputRequired("Introduce el identificador"), Length(max=80)])
    enviar = SubmitField("Enviar invitación")


class FormularioPrograma(FlaskForm):
    tasa = StringField("Puntos por euro completo", default="1", validators=[InputRequired("Completa este campo")])
    umbral1 = StringField("Puntos del nivel 1", default="1000", validators=[InputRequired("Completa este campo")])
    recompensa1 = StringField("Recompensa del nivel 1 (€)", default="10", validators=[InputRequired("Completa este campo")])
    umbral2 = StringField("Puntos del nivel 2", default="2500", validators=[InputRequired("Completa este campo")])
    recompensa2 = StringField("Recompensa del nivel 2 (€)", default="30", validators=[InputRequired("Completa este campo")])
    umbral3 = StringField("Puntos del nivel 3", default="5000", validators=[InputRequired("Completa este campo")])
    recompensa3 = StringField("Recompensa del nivel 3 (€)", default="60", validators=[InputRequired("Completa este campo")])


class FormularioRepostaje(FlaskForm):
    cliente = StringField("Identificador del cliente", validators=[InputRequired("Completa este campo"), Length(max=80)])
    referencia = StringField("Referencia del ticket", validators=[InputRequired("Completa este campo"), Length(max=128)])
    fecha = StringField("Fecha del repostaje (AAAA-MM-DD)", validators=[InputRequired("Completa este campo"), Length(max=10)])
    importe = StringField("Importe del repostaje (€)", validators=[InputRequired("Completa este campo"), Length(max=30)])


class FormularioCanje(FlaskForm):
    # La pertenencia se valida expresamente en la ruta y en el servicio.
    preparado = SelectField("Repostaje propio preparado por la estación", coerce=int, validate_choice=False)
    descuento = StringField("Saldo que quieres utilizar (€)", validators=[InputRequired("Completa este campo"), Length(max=30)])


class FormularioCorreccion(FlaskForm):
    referencia = StringField("Referencia del repostaje", render_kw={"readonly": True})
    importe = StringField("Importe del repostaje", render_kw={"readonly": True})
    revision = HiddenField(validators=[InputRequired("Completa este campo")])
    descuento = StringField("Nuevo descuento solicitado (€)", validators=[InputRequired("Completa este campo"), Length(max=30)])
