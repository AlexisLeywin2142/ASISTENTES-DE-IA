import os
import json
import logging
from pathlib import Path
from django.conf import settings

logger = logging.getLogger(__name__)

CONFIG_FILENAME = "asistente_config.json"


def get_config_path() -> Path:
    base_dir = getattr(settings, 'BASE_DIR', Path(__file__).resolve().parent.parent.parent)
    return Path(base_dir) / CONFIG_FILENAME


def mask_secret(secret: str) -> str:
    if not secret:
        return ""
    if len(secret) <= 8:
        return "***"
    return f"{secret[:4]}...{secret[-4:]}"


def load_assistant_config() -> dict:
    """
    Carga la configuración del Asistente desde asistente_config.json
    con fallback a variables de entorno.
    """
    config_file = get_config_path()
    config_data = {}

    if config_file.exists():
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config_data = json.load(f)
        except Exception as e:
            logger.error("Error al leer %s: %s", CONFIG_FILENAME, e)

    provider = config_data.get("provider", "gemini")
    model = config_data.get("model", "gemini-1.5-flash")
    temperature = float(config_data.get("temperature", 0.0))
    max_rows = int(config_data.get("max_rows_limit", 500))
    timeout = int(config_data.get("timeout_seconds", 30))
    api_key = config_data.get("api_key", "").strip()

    modelos_respaldo      = config_data.get("modelos_respaldo", [])
    reintentos_por_modelo = int(config_data.get("reintentos_por_modelo", 3))

    # Fallback a variable de entorno si la clave está vacía o es el placeholder
    if not api_key or api_key == "PEGA_AQUI_TU_API_KEY":
        env_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("LLM_API_KEY")
        if env_key:
            api_key = env_key.strip()

    return {
        "provider": provider,
        "model": model,
        "temperature": temperature,
        "max_rows_limit": max_rows,
        "timeout_seconds": timeout,
        "api_key": api_key,
        "is_configured": bool(api_key and api_key != "PEGA_AQUI_TU_API_KEY"),
        "masked_key": mask_secret(api_key),
        "modelos_respaldo": modelos_respaldo,
        "reintentos_por_modelo": reintentos_por_modelo,
    }
