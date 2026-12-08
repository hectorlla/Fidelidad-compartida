# Fidelidad compartida

Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).

**Título de la memoria** · Aplicación web de fidelización para grupos de clientes de estaciones de servicio.

**Estudiante** · Héctor Llorens Arroyo.

Aplicación web de fidelización para clientes de una estación de servicio, pensada para usarse en un navegador de escritorio. Cada cliente usa su propia cuenta y comparte puntos y saldo promocional con su grupo. La estación registra los repostajes y confirma los canjes. La administración configura cómo se acumulan los puntos y qué recompensas ofrece el programa.

## Primera instalación en Windows

Instalar Git y Python 3.12 de 64 bits con el lanzador `py`. La distribución oficial de Python para Windows ya incluye SQLite. La aplicación se ha probado con Python 3.12.10 y SQLite 3.49.1.

Abrir PowerShell en la carpeta donde se quiera guardar el proyecto. En la página de este repositorio en GitHub, abrir **Code → HTTPS** y copiar la URL. Ejecutar los comandos siguientes y pegar la URL cuando PowerShell la solicite.

```powershell
$urlRepositorio = Read-Host "URL HTTPS del repositorio"
git clone $urlRepositorio Fidelidad-compartida
cd Fidelidad-compartida
```

Desde esa carpeta, crear el entorno virtual, instalar las dependencias y preparar la configuración.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```

Pegar la clave generada después de `SECRET_KEY=` en `.env`. Cada instalación debe generar la suya. Copiar el ejemplo solo en la primera instalación para conservar una configuración existente. `.env`, `.venv` y las bases locales están excluidos de Git.

## Preparar la base de datos

```powershell
.\.venv\Scripts\python.exe -m flask --app app:crear_app db upgrade
```

`db upgrade` crea o actualiza `instance/fidelizacion.sqlite`. Para seguir el recorrido de demostración con cuentas y un ticket de ejemplo, cargar los datos ficticios una sola vez, antes de crear ninguna cuenta. Este paso es opcional si se quiere empezar con una base vacía.

```powershell
.\.venv\Scripts\python.exe -m flask --app app:crear_app demo
```

`demo` pide una contraseña ficticia de al menos ocho caracteres y crea `cliente1.demo` a `cliente5.demo`, `sin.grupo.demo`, `estacion.demo` y `admin.demo`. Las cinco primeras cuentas comparten grupo. Hay un ticket preparado, sin puntos ni saldo. La administración publica la configuración desde su pantalla antes del primer repostaje confirmado. Una segunda carga se rechaza para proteger los datos existentes.

## Arrancar la aplicación

```powershell
.\.venv\Scripts\python.exe -m flask --app app:crear_app run
```

Abrir [la aplicación local](http://127.0.0.1:5000) y mantener PowerShell abierto durante la sesión. Para detener el servidor, pulsar Ctrl+C. En las siguientes sesiones basta con ejecutar este último comando desde la carpeta del proyecto. Las cuentas y los movimientos se conservan.

## Recorrido de demostración

Partir de una base nueva con los datos del comando `demo`. Usar la contraseña ficticia elegida al cargar esos datos y cerrar sesión al cambiar de cuenta.

1. **Publicar las condiciones** · `admin.demo`

   - **Condiciones** — Introducir un punto por euro completo. Fijar las recompensas en 10 € a los 1.000 puntos, 30 € a los 2.500 y 60 € a los 5.000.
   - Revisar los valores y publicar las condiciones.

2. **Comprobar el grupo** · `cliente1.demo`

   - **Mi grupo** — Comprobar que aparecen cinco miembros.
   - **Resumen** — Revisar los niveles publicados y comprobar que el grupo empieza con **0 puntos y 0,00 €** de saldo.

3. **Registrar cinco repostajes** · `estacion.demo`

   - **Operaciones** — Preparar, revisar y confirmar un repostaje de **996 €** para cada cuenta, de `cliente1.demo` a `cliente5.demo`. Usar las referencias `APORTE-001` a `APORTE-005` en ese orden. La primera confirmación bloquea las condiciones.
   - **Historial** — Tras la quinta confirmación, comprobar que el grupo tiene **4.980 puntos y 40,00 €** de saldo.

4. **Solicitar el canje** · `cliente1.demo`

   - **Solicitar canje** — Seleccionar el ticket `DEMO-001`, de 60,00 €, e introducir un descuento de **30,00 €**. Revisar que quedan 30,00 € por pagar y enviar la solicitud.
   - **Historial** — Comprobar que la solicitud figura como pendiente.
   - **Resumen** — Comprobar que el saldo disponible sigue siendo de **40,00 €**.

5. **Confirmar el canje** · `estacion.demo`

   - **Operaciones** — Abrir `DEMO-001`, comprobar el descuento y pulsar **Confirmar canje**.
   - Los 30,00 € pagados generan 30 puntos. El grupo alcanza el último nivel y recibe 60,00 € de recompensa.

6. **Consultar el resultado desde otra cuenta** · `cliente2.demo`

   - **Resumen** — Comprobar que el grupo tiene **5.010 puntos y 70,00 €** de saldo.
   - **Historial** — Localizar la fila de `DEMO-001` y comprobar el descuento de 30,00 €, los 30 puntos y la recompensa de 60,00 €.

Para comprobar el registro y los grupos, crear otra cuenta desde la pantalla pública o usar `sin.grupo.demo`. Una cuenta puede crear un grupo individual o aceptar una invitación dirigida a ella si todavía no tiene grupo. Recibir una invitación no cambia su pertenencia.

## Comprobaciones opcionales y desarrollo

Quien solo quiera probar la aplicación puede omitir todo este apartado.

```powershell
.\.venv\Scripts\python.exe verificar.py
```

`verificar.py` ejecuta el control de construcciones excluidas, las pruebas y `pip check`. Las pruebas usan bases temporales independientes. El resultado se acompaña de revisión manual de comprensión del código y recorridos en navegador.

Quien vaya a modificar el código puede activar la comprobación automática antes de cada commit en su clon y ejecutarla por primera vez.

```powershell
git config core.hooksPath .githooks
git hook run pre-commit
```

`db current` muestra la revisión aplicada. Las nuevas migraciones se escriben con `db revision` y se revisan, sin `autogenerate`, porque el esquema incluye SQL, vistas y disparadores explícitos. `db downgrade base` se limita a una base sin cuentas para evitar borrar datos de trabajo.

El control de la base local se ejecuta sin modificar datos.

```powershell
.\.venv\Scripts\python.exe -m flask --app app:crear_app comprobar-datos
```

Las pruebas usan datos ficticios para comprobar los recorridos, los permisos y la coherencia de los movimientos. Las pruebas de concurrencia usan conexiones y sesiones independientes.

## Licencia y componentes de terceros

El código propio del proyecto se publica bajo la [licencia MIT](LICENSE).

- La tipografía Inter pertenece a The Inter Project Authors y se distribuye bajo la SIL Open Font License 1.1. [Proyecto Inter](https://github.com/rsms/inter) · [Licencia incluida con la fuente](app/static/fuentes/LICENCIA.txt).
- La plantilla de revisiones, la configuración de registro y el README inicial de la carpeta de migraciones proceden de Flask-Migrate 4.1.0, de Miguel Grinberg, con licencia MIT. [Plantillas de Flask-Migrate](https://github.com/miguelgrinberg/Flask-Migrate/tree/v4.1.0/src/flask_migrate/templates/flask) · [Licencia incluida](migrations/LICENSE-Flask-Migrate).
- Las bibliotecas de Python se instalan con sus propias licencias. El proyecto fija las versiones en [requirements.txt](requirements.txt).
