import time
import logging
from pathlib import Path
from django.conf import settings

logger = logging.getLogger(__name__)

EXPORTS_SUBDIR = "asistente_exports"
RETENCION_HORAS = 720  # 30 días

EMPRESA_NOMBRE    = "SERPICO S.R.L."
EMPRESA_RUC       = "20124762996"
EMPRESA_DIRECCION = "Av. Ejemplo 123 - Lima, Perú"


def get_empresa_datos() -> dict:
    """
    Retorna {nombre, ruc, direccion} desde la tabla Empresa (idempresa=1).
    Cae en las constantes hardcodeadas si la consulta falla.
    """
    try:
        from app_venin_web_new1.models import Empresa
        emp = Empresa.objects.get(idempresa=1)
        return {
            "nombre":    (emp.razonsocial or EMPRESA_NOMBRE).strip(),
            "ruc":       (emp.ruc         or EMPRESA_RUC).strip(),
            "direccion": (emp.direccion   or EMPRESA_DIRECCION).strip(),
        }
    except Exception:
        logger.warning("get_empresa_datos: no se pudo leer la tabla Empresa; usando valores por defecto.")
        return {
            "nombre":    EMPRESA_NOMBRE,
            "ruc":       EMPRESA_RUC,
            "direccion": EMPRESA_DIRECCION,
        }


def get_exports_dir() -> Path:
    """
    Retorna la ruta absoluta del directorio de reportes dentro de MEDIA_ROOT.
    Crea el directorio si no existe.
    """
    base_media = getattr(settings, 'MEDIA_ROOT',
                         Path(__file__).resolve().parent.parent.parent.parent / 'media')
    exports_dir = Path(base_media) / EXPORTS_SUBDIR
    exports_dir.mkdir(parents=True, exist_ok=True)
    return exports_dir


def limpiar_archivos_antiguos(horas: int = 2) -> int:
    """
    Elimina archivos .xlsx y .pdf temporales con una antigüedad mayor a 'horas'.
    Retorna la cantidad de archivos eliminados.
    """
    exports_dir = get_exports_dir()
    limite_segundos = horas * 3600
    ahora = time.time()
    eliminados = 0

    try:
        for patron in ("*.xlsx", "*.pdf"):
            for archivo in exports_dir.glob(patron):
                try:
                    if ahora - archivo.stat().st_mtime >= limite_segundos:
                        archivo.unlink(missing_ok=True)
                        eliminados += 1
                except Exception as e:
                    logger.warning("No se pudo eliminar %s: %s", archivo.name, e)
    except Exception as e:
        logger.error("Error en limpieza de exports: %s", e)

    return eliminados
