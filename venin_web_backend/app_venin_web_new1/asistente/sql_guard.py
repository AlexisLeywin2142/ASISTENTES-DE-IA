import re
import logging
import sqlparse
from sqlparse.sql import IdentifierList, Identifier, Where
from sqlparse.tokens import Keyword, DML

logger = logging.getLogger(__name__)

# Lista blanca de tablas autorizadas para lectura por el Asistente
ALLOWED_TABLES = {
    "factura",
    "detfactu",
    "compras",
    "detcompra",
    "articulos",
    "clientes",
    "proveedor",
    "sucursal",
    "personal",
    "zonas",
    "monedas",
    "cotizacion",
    "detcotiza",
    "ajuste",
    "detajuste",
    "unidades",
}

# Tablas que contienen segregación por sucursal
TABLES_REQUIRING_SUCURSAL = {
    "factura",
    "compras",
    "cotizacion",
    "ajuste",
}

# Palabras clave y funciones prohibidas (anti-inyección y DDL/DML)
FORBIDDEN_KEYWORDS = [
    r"\bINSERT\b",
    r"\bUPDATE\b",
    r"\bDELETE\b",
    r"\bDROP\b",
    r"\bALTER\b",
    r"\bTRUNCATE\b",
    r"\bRENAME\b",
    r"\bREPLACE\b",
    r"\bCREATE\b",
    r"\bGRANT\b",
    r"\bREVOKE\b",
    r"\bEXEC\b",
    r"\bEXECUTE\b",
    r"\bLOAD_FILE\b",
    r"\bINTO\s+OUTFILE\b",
    r"\bINTO\s+DUMPFILE\b",
    r"\bSLEEP\s*\(",
    r"\bBENCHMARK\s*\(",
    r"\bINFORMATION_SCHEMA\b",
    r"\bPERFORMANCE_SCHEMA\b",
    r"\bMYSQL\.",
    r"\bAUTH_USER\b",
    r"\bDJANGO_SESSION\b",
]


class SQLValidationError(Exception):
    def __init__(self, message, is_sucursal_violation=False):
        super().__init__(message)
        self.is_sucursal_violation = is_sucursal_violation


def extract_table_names(parsed_statement) -> set:
    """
    Extrae los nombres de tablas referenciadas en una consulta SQL.
    """
    tables = set()
    from_seen = False

    for token in parsed_statement.tokens:
        if token.is_whitespace:
            continue

        if token.ttype is Keyword and token.value.upper() in ("FROM", "JOIN", "INNER JOIN", "LEFT JOIN", "RIGHT JOIN"):
            from_seen = True
            continue

        if from_seen:
            if isinstance(token, IdentifierList):
                for identifier in token.get_identifiers():
                    name = identifier.get_real_name()
                    if name:
                        tables.add(name.lower().strip("`'\""))
                from_seen = False
            elif isinstance(token, Identifier):
                name = token.get_real_name()
                if name:
                    tables.add(name.lower().strip("`'\""))
                from_seen = False
            elif token.ttype is Keyword:
                # Si llega a WHERE, GROUP BY, ORDER BY, salimos de la cláusula FROM
                from_seen = False

    # Respaldo con regex por si hay subqueries o sintaxis anidada
    raw_sql = str(parsed_statement)
    regex_matches = re.findall(r"(?:FROM|JOIN)\s+`?([a-zA-Z0-9_]+)`?", raw_sql, re.IGNORECASE)
    for m in regex_matches:
        tables.add(m.lower())

    return tables


def check_sucursal_filter(raw_sql: str, sucursal_id: int) -> bool:
    """
    Verifica que el filtro de sucursal esté en la cláusula WHERE, no en HAVING,
    GROUP BY u otro contexto que no filtre filas en origen.
    """
    if not sucursal_id:
        return False

    # Extrae el contenido de la cláusula WHERE antes de GROUP BY / ORDER BY / HAVING / LIMIT
    where_match = re.search(
        r'\bWHERE\b(.+?)(?=\bGROUP\s+BY\b|\bORDER\s+BY\b|\bHAVING\b|\bLIMIT\b|$)',
        raw_sql,
        re.IGNORECASE | re.DOTALL,
    )
    if not where_match:
        return False

    where_content = where_match.group(1)
    pattern = rf"(?:[a-zA-Z0-9_]+\.)?idsucursal\s*=\s*{sucursal_id}\b"
    return bool(re.search(pattern, where_content, re.IGNORECASE))


def validate_and_sanitize_sql(sql_query: str, sucursal_id: int = None,
                              is_admin: bool = False, max_rows_limit: int = 500) -> str:
    """
    Valida rigurosamente la consulta SQL generada por el LLM:
    1. Verifica que sea una única sentencia.
    2. Verifica que sea estrictamente SELECT.
    3. Verifica que no contenga comandos peligrosos.
    4. Verifica que solo acceda a tablas de la lista blanca.
    5. Si el usuario no es admin, verifica la presencia obligatoria de idsucursal = X.
    6. Asegura la presencia de LIMIT.
    """
    cleaned = sql_query.strip().rstrip(";")
    if not cleaned:
        raise SQLValidationError("Lo siento, como asistente de solo lectura, no puedo modificar ni eliminar información. Solo estoy autorizado a realizar consultas de datos.")

    statements = sqlparse.parse(cleaned)
    if len(statements) != 1:
        raise SQLValidationError("Se detectaron múltiples sentencias SQL. Solo se permite una sola consulta.")

    stmt = statements[0]

    if stmt.get_type() != "SELECT":
        raise SQLValidationError("Lo siento, como asistente de solo lectura, no puedo modificar ni eliminar información. Solo estoy autorizado a realizar consultas de datos.")

    # Validar palabras clave y funciones prohibidas
    for pattern in FORBIDDEN_KEYWORDS:
        if re.search(pattern, cleaned, re.IGNORECASE):
            raise SQLValidationError("La consulta contiene palabras clave o funciones no autorizadas.")

    # Validar tablas permitidas
    tables_found = extract_table_names(stmt)
    # Excluir aliases de subqueries (ej: FROM (...) mensual) del chequeo
    subquery_aliases = set(re.findall(r'\)\s+(?:AS\s+)?([a-zA-Z0-9_]+)\b', cleaned, re.IGNORECASE))
    unauthorized_tables = tables_found - ALLOWED_TABLES - subquery_aliases
    if unauthorized_tables:
        raise SQLValidationError(
            f"Acceso denegado a tablas no autorizadas: {', '.join(unauthorized_tables)}"
        )

    # Validar filtro de sucursal para no administradores
    if not is_admin and sucursal_id:
        requires_sucursal = any(t in TABLES_REQUIRING_SUCURSAL for t in tables_found)
        if requires_sucursal:
            if not check_sucursal_filter(cleaned, sucursal_id):
                raise SQLValidationError(
                    f"Violación de aislamiento: La consulta debe incluir el filtro 'idsucursal = {sucursal_id}'.",
                    is_sucursal_violation=True
                )

    # Asegurar cláusula LIMIT
    limit_match = re.search(r"\bLIMIT\s+(\d+)\b", cleaned, re.IGNORECASE)
    if not limit_match:
        cleaned = f"{cleaned} LIMIT {max_rows_limit}"
    else:
        existing_limit = int(limit_match.group(1))
        if existing_limit > max_rows_limit:
            cleaned = re.sub(r"\bLIMIT\s+\d+\b", f"LIMIT {max_rows_limit}", cleaned, flags=re.IGNORECASE)

    return cleaned
