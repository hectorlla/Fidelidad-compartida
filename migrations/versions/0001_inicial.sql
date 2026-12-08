-- Proyecto desarrollado como Trabajo de Fin de Grado en Ingeniería Informática de la Universidad Internacional de La Rioja (UNIR).
-- Migración inicial. Base del laboratorio v001 adaptada a las decisiones del 25/10/2026.
CREATE TABLE usuarios (
 id INTEGER PRIMARY KEY, identificador TEXT NOT NULL UNIQUE COLLATE NOCASE,
 password_hash TEXT NOT NULL, activo INTEGER NOT NULL DEFAULT 1 CHECK(activo IN (0,1)),
 creado_en TEXT NOT NULL DEFAULT(strftime('%Y-%m-%dT%H:%M:%fZ','now'))
) STRICT;
CREATE TABLE roles (codigo TEXT PRIMARY KEY CHECK(codigo IN ('CLIENTE','ESTACION','ADMIN'))) STRICT;
INSERT INTO roles VALUES ('CLIENTE'),('ESTACION'),('ADMIN');
-- Los roles se asignan por separado y cada combinación de usuario y rol es única.
CREATE TABLE usuario_roles (
 usuario_id INTEGER NOT NULL REFERENCES usuarios(id), rol TEXT NOT NULL REFERENCES roles(codigo),
 PRIMARY KEY(usuario_id,rol)
) STRICT;
CREATE TABLE programas (
 id INTEGER PRIMARY KEY, nombre TEXT NOT NULL,
 configuracion_actual_id INTEGER,
 bloqueado_en TEXT,
 FOREIGN KEY(configuracion_actual_id,id) REFERENCES configuraciones(id,programa_id)
) STRICT;
-- Cada publicación tiene una versión y queda vinculada a la cuenta que la publica.
CREATE TABLE configuraciones (
 id INTEGER PRIMARY KEY, programa_id INTEGER NOT NULL REFERENCES programas(id),
 version INTEGER NOT NULL CHECK(version>0), puntos_por_euro INTEGER NOT NULL CHECK(puntos_por_euro BETWEEN 1 AND 1000),
 publicado_en TEXT, publicado_por INTEGER REFERENCES usuarios(id),
 CHECK((publicado_en IS NULL)=(publicado_por IS NULL)), UNIQUE(programa_id,version), UNIQUE(id,programa_id)
) STRICT;
CREATE TABLE niveles (
 id INTEGER PRIMARY KEY, configuracion_id INTEGER NOT NULL REFERENCES configuraciones(id),
 orden INTEGER NOT NULL CHECK(orden>0), umbral_puntos INTEGER NOT NULL CHECK(umbral_puntos>0),
 recompensa_centimos INTEGER NOT NULL CHECK(recompensa_centimos BETWEEN 1 AND 1000000000000),
 UNIQUE(configuracion_id,orden), UNIQUE(configuracion_id,umbral_puntos)
) STRICT;
CREATE TABLE grupos (
 id INTEGER PRIMARY KEY, programa_id INTEGER NOT NULL REFERENCES programas(id), nombre TEXT NOT NULL,
 puntos INTEGER NOT NULL DEFAULT 0 CHECK(puntos>=0), saldo_centimos INTEGER NOT NULL DEFAULT 0 CHECK(saldo_centimos>=0),
 creado_en TEXT NOT NULL DEFAULT(strftime('%Y-%m-%dT%H:%M:%fZ','now')), UNIQUE(id,programa_id)
) STRICT;
CREATE TABLE pertenencias (
 id INTEGER PRIMARY KEY, usuario_id INTEGER NOT NULL REFERENCES usuarios(id), grupo_id INTEGER NOT NULL REFERENCES grupos(id),
 desde TEXT NOT NULL DEFAULT(strftime('%Y-%m-%dT%H:%M:%fZ','now')), hasta TEXT,
 CHECK(hasta IS NULL OR hasta>=desde), UNIQUE(id,usuario_id,grupo_id)
) STRICT;
-- Solo una pertenencia sin fecha de fin puede estar activa para cada cuenta.
CREATE UNIQUE INDEX una_pertenencia_activa ON pertenencias(usuario_id) WHERE hasta IS NULL;
CREATE TABLE invitaciones (
 id INTEGER PRIMARY KEY, grupo_id INTEGER NOT NULL REFERENCES grupos(id),
 emisor_id INTEGER NOT NULL REFERENCES usuarios(id), destinatario_id INTEGER NOT NULL REFERENCES usuarios(id),
 estado TEXT NOT NULL DEFAULT 'PENDIENTE' CHECK(estado IN ('PENDIENTE','ACEPTADA')),
 creada_en TEXT NOT NULL DEFAULT(strftime('%Y-%m-%dT%H:%M:%fZ','now')), aceptada_en TEXT,
 pertenencia_id INTEGER UNIQUE REFERENCES pertenencias(id),
 CHECK(emisor_id<>destinatario_id),
 CHECK((estado='PENDIENTE' AND aceptada_en IS NULL AND pertenencia_id IS NULL) OR
       (estado='ACEPTADA' AND aceptada_en IS NOT NULL AND pertenencia_id IS NOT NULL))
) STRICT;
CREATE UNIQUE INDEX invitacion_pendiente ON invitaciones(grupo_id,destinatario_id) WHERE estado='PENDIENTE';
-- Preparar un repostaje no altera puntos, saldo ni movimientos.
CREATE TABLE repostajes_preparados (
 id INTEGER PRIMARY KEY,
 programa_id INTEGER NOT NULL,
 grupo_id INTEGER NOT NULL,
 cliente_id INTEGER NOT NULL REFERENCES usuarios(id),
 pertenencia_id INTEGER NOT NULL,
 referencia TEXT NOT NULL COLLATE NOCASE CHECK(length(trim(referencia)) BETWEEN 1 AND 128),
 fecha_repostaje TEXT NOT NULL,
 total_centimos INTEGER NOT NULL CHECK(total_centimos BETWEEN 1 AND 1000000000000),
 preparado_por INTEGER NOT NULL REFERENCES usuarios(id),
 creado_en TEXT NOT NULL DEFAULT(strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 UNIQUE(programa_id, referencia),
 FOREIGN KEY(grupo_id, programa_id) REFERENCES grupos(id, programa_id),
 FOREIGN KEY(pertenencia_id, cliente_id, grupo_id) REFERENCES pertenencias(id, usuario_id, grupo_id)
) STRICT;
CREATE TABLE solicitudes_canje (
 preparado_id INTEGER NOT NULL UNIQUE REFERENCES repostajes_preparados(id),
 id INTEGER PRIMARY KEY, programa_id INTEGER NOT NULL, grupo_id INTEGER NOT NULL,
 cliente_id INTEGER NOT NULL REFERENCES usuarios(id), pertenencia_id INTEGER NOT NULL,
 referencia TEXT NOT NULL COLLATE NOCASE CHECK(length(trim(referencia)) BETWEEN 1 AND 128), fecha_repostaje TEXT NOT NULL,
 total_centimos INTEGER NOT NULL CHECK(total_centimos BETWEEN 1 AND 1000000000000),
 descuento_centimos INTEGER NOT NULL CHECK(descuento_centimos>0 AND descuento_centimos<=total_centimos),
 estado TEXT NOT NULL DEFAULT 'PENDIENTE' CHECK(estado IN ('PENDIENTE','CONFIRMADA')),
 revision INTEGER NOT NULL DEFAULT 1 CHECK(revision>0),
 creada_en TEXT NOT NULL DEFAULT(strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 actualizada_en TEXT NOT NULL DEFAULT(strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 FOREIGN KEY(grupo_id,programa_id) REFERENCES grupos(id,programa_id),
 FOREIGN KEY(pertenencia_id,cliente_id,grupo_id) REFERENCES pertenencias(id,usuario_id,grupo_id)
) STRICT;
CREATE UNIQUE INDEX solicitud_pendiente_referencia ON solicitudes_canje(programa_id,referencia) WHERE estado='PENDIENTE';
CREATE TABLE repostajes (
 preparado_id INTEGER NOT NULL UNIQUE REFERENCES repostajes_preparados(id),
 id INTEGER PRIMARY KEY, programa_id INTEGER NOT NULL, grupo_id INTEGER NOT NULL,
 cliente_id INTEGER NOT NULL REFERENCES usuarios(id), pertenencia_id INTEGER NOT NULL,
 configuracion_id INTEGER NOT NULL, referencia TEXT NOT NULL COLLATE NOCASE CHECK(length(trim(referencia)) BETWEEN 1 AND 128),
 fecha_repostaje TEXT NOT NULL, total_centimos INTEGER NOT NULL CHECK(total_centimos BETWEEN 1 AND 1000000000000),
 descuento_centimos INTEGER NOT NULL CHECK(descuento_centimos>=0 AND descuento_centimos<=total_centimos),
 puntos_por_euro INTEGER NOT NULL CHECK(puntos_por_euro BETWEEN 1 AND 1000),
 puntos INTEGER NOT NULL CHECK(puntos=((total_centimos-descuento_centimos)/100)*puntos_por_euro),
 solicitud_id INTEGER UNIQUE REFERENCES solicitudes_canje(id),
 confirmado_por INTEGER NOT NULL REFERENCES usuarios(id),
 confirmado_en TEXT NOT NULL DEFAULT(strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 CHECK((descuento_centimos=0 AND solicitud_id IS NULL) OR (descuento_centimos>0 AND solicitud_id IS NOT NULL)),
 UNIQUE(programa_id,referencia), UNIQUE(id,grupo_id),
 FOREIGN KEY(grupo_id,programa_id) REFERENCES grupos(id,programa_id),
 FOREIGN KEY(configuracion_id,programa_id) REFERENCES configuraciones(id,programa_id),
 FOREIGN KEY(pertenencia_id,cliente_id,grupo_id) REFERENCES pertenencias(id,usuario_id,grupo_id)
) STRICT;
-- Las aportaciones suman puntos, los canjes restan saldo y las recompensas lo aumentan.
CREATE TABLE movimientos (
 id INTEGER PRIMARY KEY, repostaje_id INTEGER NOT NULL, grupo_id INTEGER NOT NULL,
 tipo TEXT NOT NULL CHECK(tipo IN ('APORTACION','CANJE','RECOMPENSA')),
 delta_puntos INTEGER NOT NULL, delta_centimos INTEGER NOT NULL,
 creado_en TEXT NOT NULL DEFAULT(strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 CHECK((tipo='APORTACION' AND delta_puntos>=0 AND delta_centimos=0) OR
       (tipo='CANJE' AND delta_puntos=0 AND delta_centimos<0) OR
       (tipo='RECOMPENSA' AND delta_puntos=0 AND delta_centimos>0)),
 UNIQUE(repostaje_id,tipo), UNIQUE(id,grupo_id),
 FOREIGN KEY(repostaje_id,grupo_id) REFERENCES repostajes(id,grupo_id)
) STRICT;
-- La restricción de grupo y nivel impide conceder dos veces la misma recompensa.
CREATE TABLE recompensas_concedidas (
 id INTEGER PRIMARY KEY, grupo_id INTEGER NOT NULL REFERENCES grupos(id), nivel_id INTEGER NOT NULL REFERENCES niveles(id),
 movimiento_id INTEGER NOT NULL, importe_centimos INTEGER NOT NULL CHECK(importe_centimos>0),
 UNIQUE(grupo_id,nivel_id), FOREIGN KEY(movimiento_id,grupo_id) REFERENCES movimientos(id,grupo_id)
) STRICT;
CREATE INDEX movimientos_grupo ON movimientos(grupo_id,id);
CREATE INDEX repostajes_cliente ON repostajes(cliente_id,confirmado_en);
CREATE INDEX solicitudes_grupo ON solicitudes_canje(grupo_id,estado);
CREATE INDEX pertenencias_grupo ON pertenencias(grupo_id);
CREATE INDEX invitaciones_destinatario ON invitaciones(destinatario_id,estado);

-- El servicio escribe el historial. El trigger mantiene su proyección de saldos.
CREATE TRIGGER proyectar_movimiento AFTER INSERT ON movimientos BEGIN
 UPDATE grupos SET puntos=puntos+NEW.delta_puntos, saldo_centimos=saldo_centimos+NEW.delta_centimos WHERE id=NEW.grupo_id;
END;
-- Antes de confirmar se comprueban las condiciones vigentes, el permiso de estación y el saldo previo.
CREATE TRIGGER validar_repostaje BEFORE INSERT ON repostajes BEGIN
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM programas p JOIN configuraciones c ON c.id=p.configuracion_actual_id
 WHERE p.id=NEW.programa_id AND c.id=NEW.configuracion_id AND c.publicado_en IS NOT NULL AND c.puntos_por_euro=NEW.puntos_por_euro)
 THEN RAISE(ABORT,'Configuracion no publicada o no vigente') END;
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM pertenencias WHERE id=NEW.pertenencia_id AND hasta IS NULL)
 THEN RAISE(ABORT,'Pertenencia inactiva') END;
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM usuarios u JOIN usuario_roles ur ON ur.usuario_id=u.id
 WHERE u.id=NEW.confirmado_por AND u.activo=1 AND ur.rol='ESTACION') THEN RAISE(ABORT,'Requiere ESTACION') END;
 SELECT CASE WHEN NEW.solicitud_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM solicitudes_canje s WHERE s.id=NEW.solicitud_id
 AND s.estado='PENDIENTE' AND s.preparado_id=NEW.preparado_id AND s.programa_id=NEW.programa_id AND s.grupo_id=NEW.grupo_id AND s.cliente_id=NEW.cliente_id
 AND s.pertenencia_id=NEW.pertenencia_id AND s.referencia=NEW.referencia AND s.fecha_repostaje=NEW.fecha_repostaje
 AND s.total_centimos=NEW.total_centimos AND s.descuento_centimos=NEW.descuento_centimos)
 THEN RAISE(ABORT,'Solicitud incoherente') END;
 SELECT CASE WHEN NEW.descuento_centimos>(SELECT saldo_centimos FROM grupos WHERE id=NEW.grupo_id)
 THEN RAISE(ABORT,'Saldo previo insuficiente') END;
END;
-- El primer repostaje confirmado fija la fecha de bloqueo del programa.
CREATE TRIGGER bloquear_programa AFTER INSERT ON repostajes BEGIN
 UPDATE programas SET bloqueado_en=COALESCE(bloqueado_en,NEW.confirmado_en) WHERE id=NEW.programa_id;
END;
CREATE TRIGGER programa_bloqueado BEFORE UPDATE ON programas WHEN OLD.bloqueado_en IS NOT NULL AND
 (NEW.configuracion_actual_id IS NOT OLD.configuracion_actual_id OR NEW.bloqueado_en IS NOT OLD.bloqueado_en) BEGIN
 SELECT RAISE(ABORT,'Condiciones bloqueadas');
END;
CREATE TRIGGER publicar_configuracion BEFORE UPDATE OF publicado_en ON configuraciones WHEN NEW.publicado_en IS NOT NULL BEGIN
 SELECT CASE WHEN (SELECT bloqueado_en FROM programas WHERE id=NEW.programa_id) IS NOT NULL THEN RAISE(ABORT,'Programa bloqueado') END;
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM usuario_roles WHERE usuario_id=NEW.publicado_por AND rol='ADMIN') THEN RAISE(ABORT,'Requiere ADMIN') END;
 SELECT CASE WHEN (SELECT COUNT(*) FROM niveles WHERE configuracion_id=NEW.id)<>3 THEN RAISE(ABORT,'Se requieren tres niveles') END;
 SELECT CASE WHEN EXISTS(SELECT 1 FROM niveles a JOIN niveles b ON a.configuracion_id=b.configuracion_id
 WHERE a.configuracion_id=NEW.id AND a.orden<b.orden AND a.umbral_puntos>=b.umbral_puntos) THEN RAISE(ABORT,'Umbrales desordenados') END;
END;
CREATE TRIGGER configuracion_inmutable BEFORE UPDATE ON configuraciones WHEN OLD.publicado_en IS NOT NULL BEGIN SELECT RAISE(ABORT,'Version publicada inmutable'); END;
CREATE TRIGGER configuracion_no_borrar BEFORE DELETE ON configuraciones WHEN OLD.publicado_en IS NOT NULL BEGIN SELECT RAISE(ABORT,'Version publicada inmutable'); END;
CREATE TRIGGER nivel_no_insertar BEFORE INSERT ON niveles WHEN (SELECT publicado_en FROM configuraciones WHERE id=NEW.configuracion_id) IS NOT NULL BEGIN SELECT RAISE(ABORT,'Niveles publicados inmutables'); END;
CREATE TRIGGER nivel_no_actualizar BEFORE UPDATE ON niveles WHEN (SELECT publicado_en FROM configuraciones WHERE id=OLD.configuracion_id) IS NOT NULL OR (SELECT publicado_en FROM configuraciones WHERE id=NEW.configuracion_id) IS NOT NULL BEGIN SELECT RAISE(ABORT,'Niveles publicados inmutables'); END;
CREATE TRIGGER nivel_no_borrar BEFORE DELETE ON niveles WHEN (SELECT publicado_en FROM configuraciones WHERE id=OLD.configuracion_id) IS NOT NULL BEGIN SELECT RAISE(ABORT,'Niveles publicados inmutables'); END;
CREATE TRIGGER repostaje_no_actualizar BEFORE UPDATE ON repostajes BEGIN SELECT RAISE(ABORT,'Repostaje confirmado inmutable'); END;
CREATE TRIGGER repostaje_no_borrar BEFORE DELETE ON repostajes BEGIN SELECT RAISE(ABORT,'Repostaje confirmado inmutable'); END;
CREATE TRIGGER movimiento_no_actualizar BEFORE UPDATE ON movimientos BEGIN SELECT RAISE(ABORT,'Historial inmutable'); END;
CREATE TRIGGER movimiento_no_borrar BEFORE DELETE ON movimientos BEGIN SELECT RAISE(ABORT,'Historial inmutable'); END;
CREATE TRIGGER recompensa_no_actualizar BEFORE UPDATE ON recompensas_concedidas BEGIN SELECT RAISE(ABORT,'Concesion inmutable'); END;
CREATE TRIGGER recompensa_no_borrar BEFORE DELETE ON recompensas_concedidas BEGIN SELECT RAISE(ABORT,'Concesion inmutable'); END;
CREATE TRIGGER solicitud_confirmada_inmutable BEFORE UPDATE ON solicitudes_canje WHEN OLD.estado='CONFIRMADA' BEGIN SELECT RAISE(ABORT,'Solicitud confirmada inmutable'); END;
-- Comparar el resumen guardado con la suma de los movimientos de cada grupo.
CREATE VIEW conciliacion AS
 SELECT g.id AS grupo_id,g.puntos,g.saldo_centimos,
 COALESCE(SUM(m.delta_puntos),0) AS puntos_historial, COALESCE(SUM(m.delta_centimos),0) AS saldo_historial,
 g.puntos=COALESCE(SUM(m.delta_puntos),0) AND g.saldo_centimos=COALESCE(SUM(m.delta_centimos),0) AS coincide
 FROM grupos g LEFT JOIN movimientos m ON m.grupo_id=g.id GROUP BY g.id;
CREATE VIEW historial AS
 SELECT m.*,r.referencia,r.cliente_id,r.confirmado_por,r.configuracion_id,r.fecha_repostaje
 FROM movimientos m JOIN repostajes r ON r.id=m.repostaje_id;

-- El origen preparado debe corresponder con la copia que se confirma.
CREATE TRIGGER validar_preparacion BEFORE INSERT ON repostajes_preparados BEGIN
 SELECT CASE WHEN NOT EXISTS (
 SELECT 1 FROM usuarios u JOIN usuario_roles r ON r.usuario_id=u.id
 WHERE u.id=NEW.preparado_por AND u.activo=1 AND r.rol='ESTACION'
 ) THEN RAISE(ABORT,'Requiere ESTACION') END;
 SELECT CASE WHEN NOT EXISTS (
 SELECT 1 FROM pertenencias p JOIN usuarios u ON u.id=p.usuario_id
 JOIN usuario_roles r ON r.usuario_id=u.id
 WHERE p.id=NEW.pertenencia_id AND p.hasta IS NULL AND u.activo=1 AND r.rol='CLIENTE'
 ) THEN RAISE(ABORT,'Cliente sin pertenencia activa') END;
END;
CREATE TRIGGER preparado_no_actualizar BEFORE UPDATE ON repostajes_preparados BEGIN
 SELECT RAISE(ABORT,'Los datos preparados son inmutables');
END;
CREATE TRIGGER preparado_no_borrar BEFORE DELETE ON repostajes_preparados BEGIN
 SELECT RAISE(ABORT,'Los datos preparados se conservan');
END;
CREATE TRIGGER origen_solicitudes_canje_insert BEFORE INSERT ON solicitudes_canje BEGIN
 SELECT CASE WHEN NOT EXISTS (
 SELECT 1 FROM repostajes_preparados p
 WHERE p.id=NEW.preparado_id AND p.programa_id=NEW.programa_id
 AND p.grupo_id=NEW.grupo_id AND p.cliente_id=NEW.cliente_id
 AND p.pertenencia_id=NEW.pertenencia_id AND p.referencia=NEW.referencia
 AND p.fecha_repostaje=NEW.fecha_repostaje AND p.total_centimos=NEW.total_centimos
 ) THEN RAISE(ABORT,'Los datos no coinciden con el repostaje preparado') END;
END;
CREATE TRIGGER origen_solicitudes_canje_update BEFORE UPDATE ON solicitudes_canje BEGIN
 SELECT CASE WHEN NOT EXISTS (
 SELECT 1 FROM repostajes_preparados p
 WHERE p.id=NEW.preparado_id AND p.programa_id=NEW.programa_id
 AND p.grupo_id=NEW.grupo_id AND p.cliente_id=NEW.cliente_id
 AND p.pertenencia_id=NEW.pertenencia_id AND p.referencia=NEW.referencia
 AND p.fecha_repostaje=NEW.fecha_repostaje AND p.total_centimos=NEW.total_centimos
 ) THEN RAISE(ABORT,'Los datos no coinciden con el repostaje preparado') END;
END;
CREATE TRIGGER origen_repostajes_insert BEFORE INSERT ON repostajes BEGIN
 SELECT CASE WHEN NOT EXISTS (
 SELECT 1 FROM repostajes_preparados p
 WHERE p.id=NEW.preparado_id AND p.programa_id=NEW.programa_id
 AND p.grupo_id=NEW.grupo_id AND p.cliente_id=NEW.cliente_id
 AND p.pertenencia_id=NEW.pertenencia_id AND p.referencia=NEW.referencia
 AND p.fecha_repostaje=NEW.fecha_repostaje AND p.total_centimos=NEW.total_centimos
 ) THEN RAISE(ABORT,'Los datos no coinciden con el repostaje preparado') END;
END;
