import re
import sqlite3
import logging
from datetime import datetime
from pathlib import Path
from django.conf import settings

_SUCURSAL_NOTICE_RE = re.compile(
    r'^Solo tienes acceso a la Sucursal[^.]+\.\s*Se muestran los datos de tu sucursal\.\s*',
    re.IGNORECASE,
)


def _limpiar_nombre_plantilla(nombre: str) -> str:
    if not nombre:
        return nombre
    cleaned = _SUCURSAL_NOTICE_RE.sub('', nombre).strip()
    return cleaned or nombre

logger = logging.getLogger(__name__)

AUDIT_DB_FILENAME = "asistente_audit.sqlite3"


def get_audit_db_path() -> Path:
    base_dir = getattr(settings, 'BASE_DIR', Path(__file__).resolve().parent.parent.parent)
    return Path(base_dir) / AUDIT_DB_FILENAME


def get_connection():
    db_path = get_audit_db_path()
    conn = sqlite3.connect(str(db_path), timeout=10.0)
    conn.row_factory = sqlite3.Row
    return conn


def init_audit_db():
    """
    Inicializa las tablas de auditoría en la base de datos SQLite local (fuera de MySQL).
    """
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS asistente_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                username TEXT,
                sucursal_id INTEGER,
                pregunta TEXT,
                sql_generado TEXT,
                estado TEXT,
                filas_devueltas INTEGER DEFAULT 0,
                tiempo_ejecucion_ms REAL DEFAULT 0.0,
                mensaje_error TEXT,
                created_at TEXT,
                excel_filename TEXT,
                pdf_filename TEXT,
                excel_grafico_filename TEXT,
                pdf_grafico_filename TEXT,
                modelo_usado TEXT,
                categoria TEXT,
                explicacion TEXT,
                resumen TEXT
            )
            """)
            # Migraciones no destructivas: añadir columnas si la tabla ya existía sin ellas
            for col_def in [
                "ALTER TABLE asistente_logs ADD COLUMN excel_filename TEXT",
                "ALTER TABLE asistente_logs ADD COLUMN pdf_filename TEXT",
                "ALTER TABLE asistente_logs ADD COLUMN excel_grafico_filename TEXT",
                "ALTER TABLE asistente_logs ADD COLUMN pdf_grafico_filename TEXT",
                "ALTER TABLE asistente_logs ADD COLUMN modelo_usado TEXT",
                "ALTER TABLE asistente_logs ADD COLUMN categoria TEXT",
                "ALTER TABLE asistente_logs ADD COLUMN explicacion TEXT",
                "ALTER TABLE asistente_logs ADD COLUMN resumen TEXT",
            ]:
                try:
                    cursor.execute(col_def)
                except Exception:
                    pass  # La columna ya existe
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS asistente_feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                log_id INTEGER,
                user_id INTEGER,
                username TEXT,
                rating INTEGER,
                comentario TEXT,
                created_at TEXT
            )
            """)
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS asistente_conversacion (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                log_id INTEGER NOT NULL,
                estado TEXT NOT NULL DEFAULT 'respondido',
                diseno_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """)
            # Migración no destructiva: plantilla_id en asistente_conversacion
            try:
                cursor.execute(
                    "ALTER TABLE asistente_conversacion ADD COLUMN plantilla_id INTEGER"
                )
            except Exception:
                pass  # La columna ya existe
            # Migración no destructiva: historial_disenos_json en asistente_conversacion
            try:
                cursor.execute(
                    "ALTER TABLE asistente_conversacion ADD COLUMN historial_disenos_json TEXT"
                )
            except Exception:
                pass  # La columna ya existe
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS asistente_plantilla (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                categoria TEXT NOT NULL,
                firma_columnas TEXT NOT NULL,
                nombre TEXT NOT NULL,
                diseno_json TEXT NOT NULL,
                pregunta_ejemplo TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                ultima_vez TEXT NOT NULL,
                veces_usada INTEGER NOT NULL DEFAULT 1
            )
            """)
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS asistente_contexto (
                user_id  INTEGER PRIMARY KEY,
                turnos_json        TEXT,
                tema_activo_json   TEXT,
                pregunta_pendiente TEXT,
                updated_at         TEXT NOT NULL
            )
            """)
            conn.commit()
    except Exception as e:
        logger.error("Error al inicializar la base de auditoría SQLite: %s", e)


def log_query(user_id: int, username: str, sucursal_id: int, pregunta: str,
              sql_generado: str = None, estado: str = "OK",
              filas_devueltas: int = 0, tiempo_ejecucion_ms: float = 0.0,
              mensaje_error: str = None, excel_filename: str = None,
              pdf_filename: str = None, excel_grafico_filename: str = None,
              pdf_grafico_filename: str = None,
              modelo_usado: str = None, categoria: str = None,
              explicacion: str = None, resumen: str = None) -> int:
    """
    Registra una consulta en la base de auditoría SQLite (metadatos sin contenido de filas).
    """
    init_audit_db()
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT INTO asistente_logs (
                user_id, username, sucursal_id, pregunta, sql_generado,
                estado, filas_devueltas, tiempo_ejecucion_ms, mensaje_error, created_at,
                excel_filename, pdf_filename, excel_grafico_filename, pdf_grafico_filename,
                modelo_usado, categoria, explicacion, resumen
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                user_id,
                username,
                sucursal_id,
                pregunta,
                sql_generado,
                estado,
                filas_devueltas,
                tiempo_ejecucion_ms,
                mensaje_error,
                datetime.now().isoformat(),
                excel_filename,
                pdf_filename,
                excel_grafico_filename,
                pdf_grafico_filename,
                modelo_usado,
                categoria,
                explicacion,
                resumen,
            ))
            conn.commit()
            return cursor.lastrowid
    except Exception as e:
        logger.error("Error al registrar auditoría en SQLite: %s", e)
        return -1


def save_feedback(log_id: int, user_id: int, username: str, rating: int, comentario: str = None) -> bool:
    """
    Registra feedback de usuario (1 para positivo, -1 para negativo).
    """
    init_audit_db()
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT INTO asistente_feedback (
                log_id, user_id, username, rating, comentario, created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """, (
                log_id,
                user_id,
                username,
                rating,
                comentario,
                datetime.now().isoformat()
            ))
            conn.commit()
            return True
    except Exception as e:
        logger.error("Error al registrar feedback en SQLite: %s", e)
        return False


def delete_user_history(user_id: int) -> bool:
    """Elimina todos los registros del historial del usuario."""
    init_audit_db()
    try:
        with get_connection() as conn:
            conn.cursor().execute(
                "DELETE FROM asistente_logs WHERE user_id = ?", (user_id,)
            )
            conn.commit()
        vaciar_contexto(user_id)
        return True
    except Exception as e:
        logger.error("Error al vaciar historial del usuario %s: %s", user_id, e)
        return False


def purge_old_logs(hours: int = 24) -> int:
    """Elimina registros con más de `hours` horas de antigüedad. Retorna cantidad eliminada."""
    init_audit_db()
    from datetime import timedelta
    cutoff = (datetime.now() - timedelta(hours=hours)).isoformat()
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM asistente_logs WHERE created_at < ?", (cutoff,))
            conn.commit()
            return cursor.rowcount
    except Exception as e:
        logger.error("Error al purgar registros antiguos del historial: %s", e)
        return 0


def get_log_by_id(log_id: int) -> dict:
    """Obtiene un registro de auditoría por su ID. Retorna None si no existe."""
    init_audit_db()
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT id, user_id, username, sucursal_id, pregunta, sql_generado,
                   estado, filas_devueltas, tiempo_ejecucion_ms, created_at,
                   excel_filename, pdf_filename, excel_grafico_filename, pdf_grafico_filename,
                   modelo_usado, categoria, explicacion, resumen
            FROM asistente_logs
            WHERE id = ?
            """, (log_id,))
            row = cursor.fetchone()
            return dict(row) if row else None
    except Exception as e:
        logger.error("Error al obtener log_id=%s desde SQLite: %s", log_id, e)
        return None


def update_log_files(log_id: int, excel_filename: str = None, pdf_filename: str = None,
                     excel_grafico_filename: str = None, pdf_grafico_filename: str = None) -> bool:
    """Actualiza los nombres de archivo de reporte en un log existente."""
    init_audit_db()
    try:
        with get_connection() as conn:
            conn.cursor().execute("""
            UPDATE asistente_logs
            SET excel_filename = ?, pdf_filename = ?,
                excel_grafico_filename = ?, pdf_grafico_filename = ?
            WHERE id = ?
            """, (excel_filename, pdf_filename, excel_grafico_filename, pdf_grafico_filename, log_id))
            conn.commit()
            return True
    except Exception as e:
        logger.error("Error al actualizar archivos en log_id=%s: %s", log_id, e)
        return False


def get_ultimas_consultas(user_id: int, n: int = 3) -> list:
    """
    Devuelve las últimas N consultas de datos exitosas del usuario (excluye conversaciones
    y errores) para usarlas como contexto de seguimiento en Gemini.
    """
    init_audit_db()
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT pregunta, explicacion, resumen, filas_devueltas, sql_generado
            FROM asistente_logs
            WHERE user_id = ?
              AND estado = 'OK'
              AND (categoria IS NULL OR categoria != 'conversacion')
              AND sql_generado IS NOT NULL AND sql_generado != ''
            ORDER BY id DESC
            LIMIT ?
            """, (user_id, n))
            return [dict(row) for row in cursor.fetchall()]
    except Exception as e:
        logger.error("Error al obtener ultimas consultas (user_id=%s): %s", user_id, e)
        return []


def get_user_history(user_id: int, limit: int = 20, days: int = 7) -> list:
    """
    Obtiene las últimas preguntas realizadas por el usuario desde SQLite,
    filtrando solo los últimos `days` días.
    """
    init_audit_db()
    from datetime import timedelta
    cutoff = (datetime.now() - timedelta(days=days)).isoformat()
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT id, pregunta, sql_generado, estado, filas_devueltas, tiempo_ejecucion_ms, created_at,
                   excel_filename, pdf_filename, excel_grafico_filename, pdf_grafico_filename
            FROM asistente_logs
            WHERE user_id = ? AND created_at >= ?
            ORDER BY id DESC
            LIMIT ?
            """, (user_id, cutoff, limit))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    except Exception as e:
        logger.error("Error al obtener historial desde SQLite: %s", e)
        return []


def crear_conversacion(user_id: int, log_id: int, plantilla_id: int = None) -> int:
    """
    Crea un registro en asistente_conversacion con estado='respondido'.
    Retorna el ID del registro creado, o -1 si falla.
    """
    init_audit_db()
    now = datetime.now().isoformat()
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT INTO asistente_conversacion
                (user_id, log_id, estado, diseno_json, plantilla_id, created_at, updated_at)
            VALUES (?, ?, 'respondido', NULL, ?, ?, ?)
            """, (user_id, log_id, plantilla_id, now, now))
            conn.commit()
            return cursor.lastrowid
    except Exception as e:
        logger.error("Error al crear conversacion (user_id=%s, log_id=%s): %s", user_id, log_id, e)
        return -1


def get_conversacion_activa(user_id: int) -> dict:
    """
    Devuelve la conversación más reciente del usuario con estado 'respondido' o 'vista_previa'
    creada en los últimos 60 minutos. Retorna None si no existe.
    """
    init_audit_db()
    from datetime import timedelta
    cutoff = (datetime.now() - timedelta(minutes=60)).isoformat()
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT c.id, c.user_id, c.log_id, c.estado, c.diseno_json, c.plantilla_id,
                   c.historial_disenos_json, c.created_at, c.updated_at,
                   l.pregunta, l.sql_generado, l.categoria, l.explicacion, l.resumen,
                   l.filas_devueltas, l.sucursal_id
            FROM asistente_conversacion c
            JOIN asistente_logs l ON c.log_id = l.id
            WHERE c.user_id = ?
              AND c.estado IN ('respondido', 'vista_previa', 'generado')
              AND c.created_at >= ?
            ORDER BY c.id DESC
            LIMIT 1
            """, (user_id, cutoff))
            row = cursor.fetchone()
            return dict(row) if row else None
    except Exception as e:
        logger.error("Error al obtener conversacion activa (user_id=%s): %s", user_id, e)
        return None


def get_ultima_conv_cancelada(user_id: int) -> dict:
    """
    Devuelve la conversación cancelada más reciente del usuario (últimos 60 min).
    Usada cuando el usuario dice 'generalo' tras haber cancelado.
    """
    init_audit_db()
    from datetime import timedelta
    cutoff = (datetime.now() - timedelta(minutes=60)).isoformat()
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT c.id, c.user_id, c.log_id, c.estado, c.diseno_json, c.plantilla_id,
                   c.historial_disenos_json, c.created_at, c.updated_at,
                   l.pregunta, l.sql_generado, l.categoria, l.explicacion, l.resumen,
                   l.filas_devueltas, l.sucursal_id
            FROM asistente_conversacion c
            JOIN asistente_logs l ON c.log_id = l.id
            WHERE c.user_id = ?
              AND c.estado = 'cancelado'
              AND c.created_at >= ?
            ORDER BY c.id DESC
            LIMIT 1
            """, (user_id, cutoff))
            row = cursor.fetchone()
            return dict(row) if row else None
    except Exception as e:
        logger.error("Error al obtener conv cancelada (user_id=%s): %s", user_id, e)
        return None


def actualizar_conversacion(
    conv_id: int,
    estado: str = None,
    diseno: dict = None,
    historial_disenos: list = None,
) -> bool:
    """
    Actualiza estado, diseno_json y/o historial_disenos_json de una conversación existente.
    """
    init_audit_db()
    import json
    now = datetime.now().isoformat()
    hist_str = json.dumps(historial_disenos, ensure_ascii=False) if historial_disenos is not None else None
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            sets = []
            params = []
            if estado is not None:
                sets.append("estado = ?"); params.append(estado)
            if diseno is not None:
                sets.append("diseno_json = ?"); params.append(json.dumps(diseno, ensure_ascii=False))
            if hist_str is not None:
                sets.append("historial_disenos_json = ?"); params.append(hist_str)
            if not sets:
                return True
            sets.append("updated_at = ?"); params.append(now)
            params.append(conv_id)
            cursor.execute(
                f"UPDATE asistente_conversacion SET {', '.join(sets)} WHERE id = ?",
                params,
            )
            conn.commit()
            return True
    except Exception as e:
        logger.error("Error al actualizar conversacion id=%s: %s", conv_id, e)
        return False


# ── Contexto de conversación ─────────────────────────────────────────────────

def get_contexto_activo(user_id: int) -> dict | None:
    """
    Devuelve el contexto del usuario si updated_at está dentro de los últimos 60 min.
    Incluye claves: turnos (list), tema_activo (dict|None), pregunta_pendiente (str|None).
    Retorna None si no existe o está expirado.
    """
    import json
    from datetime import timedelta
    init_audit_db()
    cutoff = (datetime.now() - timedelta(minutes=60)).isoformat()
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT turnos_json, tema_activo_json, pregunta_pendiente, updated_at "
                "FROM asistente_contexto WHERE user_id = ? AND updated_at >= ?",
                (user_id, cutoff),
            )
            row = cursor.fetchone()
            if not row:
                return None
            turnos = json.loads(row["turnos_json"]) if row["turnos_json"] else []
            tema = json.loads(row["tema_activo_json"]) if row["tema_activo_json"] else None
            return {
                "turnos": turnos,
                "tema_activo": tema,
                "pregunta_pendiente": row["pregunta_pendiente"],
            }
    except Exception as e:
        logger.error("Error al obtener contexto_activo (user_id=%s): %s", user_id, e)
        return None


def upsert_contexto(user_id: int, nuevo_turno: dict | None,
                    tema_activo: dict | None, pregunta_pendiente) -> None:
    """
    Inserta o actualiza la fila de contexto del usuario.
    - nuevo_turno: dict {pregunta, resumen, ts} → se añade al final de turnos_json (máx 6).
    - tema_activo: dict → actualiza tema_activo_json; None → no toca tema existente.
    - pregunta_pendiente: str → guarda; None → borra (aclaración resuelta).
    """
    import json
    init_audit_db()
    now = datetime.now().isoformat()
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT turnos_json, tema_activo_json FROM asistente_contexto WHERE user_id = ?",
                (user_id,),
            )
            row = cursor.fetchone()
            # Turnos
            if row and row["turnos_json"]:
                turnos = json.loads(row["turnos_json"])
            else:
                turnos = []
            if nuevo_turno:
                turno_limpio = {
                    "pregunta": str(nuevo_turno.get("pregunta", ""))[:300],
                    "resumen":  str(nuevo_turno.get("resumen", ""))[:300],
                    "ts":       nuevo_turno.get("ts", now),
                }
                turnos.append(turno_limpio)
                turnos = turnos[-6:]  # máx 6, más reciente al final
            # Tema
            if tema_activo is not None:
                tema_str = json.dumps(tema_activo, ensure_ascii=False)
            elif row and row["tema_activo_json"]:
                tema_str = row["tema_activo_json"]
            else:
                tema_str = None
            turnos_str = json.dumps(turnos, ensure_ascii=False)
            if row:
                cursor.execute(
                    "UPDATE asistente_contexto "
                    "SET turnos_json=?, tema_activo_json=?, pregunta_pendiente=?, updated_at=? "
                    "WHERE user_id=?",
                    (turnos_str, tema_str, pregunta_pendiente, now, user_id),
                )
            else:
                cursor.execute(
                    "INSERT INTO asistente_contexto "
                    "(user_id, turnos_json, tema_activo_json, pregunta_pendiente, updated_at) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (user_id, turnos_str, tema_str, pregunta_pendiente, now),
                )
            conn.commit()
    except Exception as e:
        logger.error("Error al upsert contexto (user_id=%s): %s", user_id, e)


def vaciar_contexto(user_id: int) -> None:
    """Elimina la fila de contexto activo del usuario."""
    init_audit_db()
    try:
        with get_connection() as conn:
            conn.cursor().execute(
                "DELETE FROM asistente_contexto WHERE user_id = ?", (user_id,)
            )
            conn.commit()
    except Exception as e:
        logger.error("Error al vaciar contexto (user_id=%s): %s", user_id, e)


# ── Etapa 4: Plantillas de reporte ───────────────────────────────────────────

def guardar_o_actualizar_plantilla(
    user_id: int, categoria: str, firma: str,
    nombre: str, diseno: dict, pregunta: str
) -> int:
    """
    Crea o actualiza la plantilla de diseño para (user_id, categoria, firma_columnas).
    Si ya existe, incrementa veces_usada y actualiza diseño/nombre/timestamps.
    Retorna el ID de la plantilla, o -1 si falla.
    """
    import json
    init_audit_db()
    now = datetime.now().isoformat()
    diseno_str = json.dumps(diseno, ensure_ascii=False)
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id, veces_usada FROM asistente_plantilla "
                "WHERE user_id = ? AND categoria = ? AND firma_columnas = ?",
                (user_id, categoria, firma)
            )
            row = cursor.fetchone()
            if row:
                cursor.execute("""
                UPDATE asistente_plantilla
                SET nombre = ?, diseno_json = ?, pregunta_ejemplo = ?,
                    updated_at = ?, ultima_vez = ?, veces_usada = ?
                WHERE id = ?
                """, (nombre, diseno_str, pregunta, now, now, row["veces_usada"] + 1, row["id"]))
                conn.commit()
                return row["id"]
            else:
                cursor.execute("""
                INSERT INTO asistente_plantilla
                    (user_id, categoria, firma_columnas, nombre, diseno_json,
                     pregunta_ejemplo, created_at, updated_at, ultima_vez, veces_usada)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """, (user_id, categoria, firma, nombre, diseno_str, pregunta, now, now, now))
                conn.commit()
                return cursor.lastrowid
    except Exception as e:
        logger.error("Error al guardar plantilla (user_id=%s): %s", user_id, e)
        return -1


def buscar_plantilla(user_id: int, categoria: str, firma: str) -> dict:
    """
    Busca la mejor plantilla para (user_id, categoria) con ≥70 % de columnas coincidentes.
    'firma' es '|'.join(sorted(columns)) de la consulta actual.
    Retorna dict con clave 'diseno' (ya deserializado) o None.
    """
    import json
    init_audit_db()
    try:
        query_cols = set(firma.split("|")) if firma else set()
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT id, user_id, categoria, firma_columnas, nombre, diseno_json,
                   pregunta_ejemplo, created_at, updated_at, ultima_vez, veces_usada
            FROM asistente_plantilla
            WHERE user_id = ? AND categoria = ?
            ORDER BY veces_usada DESC, ultima_vez DESC
            """, (user_id, categoria))
            rows = cursor.fetchall()
            best = None
            best_ratio = 0.0
            for row in rows:
                tmpl_cols = set(row["firma_columnas"].split("|")) if row["firma_columnas"] else set()
                if not tmpl_cols:
                    continue
                overlap = len(query_cols & tmpl_cols) / len(tmpl_cols)
                if overlap >= 0.70 and overlap > best_ratio:
                    best_ratio = overlap
                    best = row
            if best is None:
                return None
            d = dict(best)
            try:
                d["diseno"] = json.loads(d["diseno_json"])
            except Exception:
                d["diseno"] = {}
            return d
    except Exception as e:
        logger.error("Error al buscar plantilla (user_id=%s): %s", user_id, e)
        return None


def get_plantilla_by_id(user_id: int, plantilla_id: int) -> dict:
    """
    Obtiene una plantilla por ID, verificando que pertenece al usuario.
    Retorna dict con clave 'diseno' (ya deserializado) o None.
    """
    import json
    init_audit_db()
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT id, user_id, categoria, firma_columnas, nombre, diseno_json,
                   pregunta_ejemplo, created_at, updated_at, ultima_vez, veces_usada
            FROM asistente_plantilla
            WHERE id = ? AND user_id = ?
            """, (plantilla_id, user_id))
            row = cursor.fetchone()
            if not row:
                return None
            d = dict(row)
            try:
                d["diseno"] = json.loads(d["diseno_json"])
            except Exception:
                d["diseno"] = {}
            return d
    except Exception as e:
        logger.error("Error al obtener plantilla id=%s: %s", plantilla_id, e)
        return None


def listar_plantillas(user_id: int) -> list:
    """
    Devuelve todas las plantillas del usuario, ordenadas por ultima_vez desc.
    Cada item incluye la clave 'diseno' ya deserializada.
    """
    import json
    init_audit_db()
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT id, categoria, nombre, diseno_json, firma_columnas,
                   pregunta_ejemplo, ultima_vez, veces_usada, created_at
            FROM asistente_plantilla
            WHERE user_id = ?
            ORDER BY ultima_vez DESC
            """, (user_id,))
            rows = cursor.fetchall()
            result = []
            for row in rows:
                d = dict(row)
                try:
                    d["diseno"] = json.loads(d["diseno_json"])
                except Exception:
                    d["diseno"] = {}
                d["nombre"] = _limpiar_nombre_plantilla(d.get("nombre") or "")
                result.append(d)
            return result
    except Exception as e:
        logger.error("Error al listar plantillas (user_id=%s): %s", user_id, e)
        return []


def eliminar_plantilla(user_id: int, plantilla_id: int) -> bool:
    """
    Elimina la plantilla solo si pertenece al usuario.
    Retorna True si se eliminó, False si no existía o no es del usuario.
    """
    init_audit_db()
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM asistente_plantilla WHERE id = ? AND user_id = ?",
                (plantilla_id, user_id)
            )
            conn.commit()
            return cursor.rowcount > 0
    except Exception as e:
        logger.error("Error al eliminar plantilla (user_id=%s, id=%s): %s", user_id, plantilla_id, e)
        return False


# ── Mis Reportes ─────────────────────────────────────────────────────────────

def get_user_reports(user_id: int, dias: int = 30,
                     tipo: str = None, buscar: str = None) -> list:
    """
    Devuelve los logs del usuario que tienen pdf_filename o excel_filename,
    ordenados por created_at desc.  Filtra por rango de días, tipo (pdf/excel)
    y texto libre sobre pregunta/resumen/categoria.
    """
    from datetime import timedelta
    init_audit_db()
    cutoff = (datetime.now() - timedelta(days=dias)).isoformat()
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT id, created_at, pregunta, resumen, explicacion, categoria,
                   filas_devueltas, pdf_filename, excel_filename
            FROM asistente_logs
            WHERE user_id = ?
              AND created_at >= ?
              AND (pdf_filename IS NOT NULL OR excel_filename IS NOT NULL)
            ORDER BY created_at DESC
            """, (user_id, cutoff))
            result = [dict(row) for row in cursor.fetchall()]

        if tipo == 'pdf':
            result = [r for r in result if r.get('pdf_filename')]
        elif tipo == 'excel':
            result = [r for r in result if r.get('excel_filename')]

        if buscar:
            q = buscar.lower()
            result = [r for r in result if
                      q in (r.get('pregunta') or '').lower() or
                      q in (r.get('resumen') or '').lower() or
                      q in (r.get('categoria') or '').lower()]

        return result
    except Exception as e:
        logger.error("Error al obtener reportes del usuario %s: %s", user_id, e)
        return []


def quitar_archivos_de_log(log_id: int, user_id: int) -> bool:
    """
    Pone en NULL los campos de archivo de un log sin borrar la fila
    (preserva evidencia de auditoría).  Verifica que el log sea del usuario.
    """
    init_audit_db()
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            UPDATE asistente_logs
            SET pdf_filename = NULL, excel_filename = NULL,
                excel_grafico_filename = NULL, pdf_grafico_filename = NULL
            WHERE id = ? AND user_id = ?
            """, (log_id, user_id))
            conn.commit()
            return cursor.rowcount > 0
    except Exception as e:
        logger.error("Error al quitar archivos de log_id=%s: %s", log_id, e)
        return False


# ── Verificación de archivos ──────────────────────────────────────────────────

def _init_verificacion_table():
    """Crea la tabla asistente_verificacion si no existe."""
    try:
        with get_connection() as conn:
            conn.cursor().execute("""
            CREATE TABLE IF NOT EXISTS asistente_verificacion (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                username TEXT NOT NULL,
                nombre_archivo TEXT,
                tipo_archivo TEXT,
                log_id_origen INTEGER,
                filas_archivo INTEGER DEFAULT 0,
                filas_sistema INTEGER DEFAULT 0,
                filas_difieren INTEGER DEFAULT 0,
                resumen TEXT,
                created_at TEXT NOT NULL
            )
            """)
            conn.commit()
    except Exception as e:
        logger.error("Error al inicializar tabla asistente_verificacion: %s", e)


def log_verificacion(user_id: int, username: str, nombre_archivo: str,
                     tipo_archivo: str, log_id_origen: int = None,
                     filas_archivo: int = 0, filas_sistema: int = 0,
                     filas_difieren: int = 0, resumen: str = None) -> int:
    """Registra una verificación de archivo. Retorna el ID del registro."""
    init_audit_db()
    _init_verificacion_table()
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT INTO asistente_verificacion (
                user_id, username, nombre_archivo, tipo_archivo, log_id_origen,
                filas_archivo, filas_sistema, filas_difieren, resumen, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (user_id, username, nombre_archivo, tipo_archivo, log_id_origen,
                  filas_archivo, filas_sistema, filas_difieren, resumen,
                  datetime.now().isoformat()))
            conn.commit()
            return cursor.lastrowid
    except Exception as e:
        logger.error("Error al registrar verificacion: %s", e)
        return -1
