import json
import re
import time
import logging
import requests
from .config_loader import load_assistant_config

logger = logging.getLogger(__name__)

_RE_EMOJI = re.compile(
    '['
    '\U0001F300-\U0001F9FF'
    '\U0001FA00-\U0001FAFF'
    '\u2600-\u26FF'
    '\u2700-\u27BF'
    '\u25A0-\u25FF'
    '\uFE00-\uFE0F'
    ']',
    flags=re.UNICODE,
)
_TEXT_FIELDS = ('respuesta', 'explicacion', 'resumen', 'mensaje')


def _strip_emojis_from_response(parsed: dict) -> dict:
    """Elimina emojis de los campos de texto de la respuesta de Gemini."""
    for field in _TEXT_FIELDS:
        if isinstance(parsed.get(field), str):
            parsed[field] = _RE_EMOJI.sub('', parsed[field]).strip()
    return parsed

GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

_RETRIABLE_HTTP = {429, 500, 502, 503}
_SKIP_HTTP      = {400, 401, 403}


class GeminiClientError(Exception):
    pass


def _extract_json_object(text: str) -> str:
    """Extrae el primer objeto {…} del texto, ignorando fences markdown o texto extra."""
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n?", "", text)
        text = re.sub(r"\n?```$", "", text.strip()).strip()
    start = text.find("{")
    if start == -1:
        return text
    depth = 0
    for i, ch in enumerate(text[start:], start):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start: i + 1]
    return text[start:]


def _call_gemini_model(model, api_key, system_prompt, user_prompt, temperature, timeout) -> str:
    """Llama a Gemini via header x-goog-api-key (nunca en URL). Retorna texto raw."""
    url = GEMINI_API_URL.format(model=model)
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
    }
    payload = {
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": 1024,
            "responseMimeType": "application/json",
        },
    }
    resp = requests.post(url, json=payload, headers=headers, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()
    candidates = data.get("candidates", [])
    if not candidates:
        raise GeminiClientError("Sin candidatos en respuesta.")
    parts = candidates[0].get("content", {}).get("parts", [])
    if not parts:
        raise GeminiClientError("Partes vacías en respuesta.")
    return parts[0].get("text", "")



def _try_with_retries(provider: str, model: str, call_fn, max_retries: int) -> str:
    """Reintenta call_fn() con backoff 1s/2s/4s ante errores retriables."""
    last_err = "desconocido"
    for attempt in range(max_retries):
        try:
            return call_fn()
        except requests.exceptions.Timeout:
            last_err = "timeout"
            logger.warning("[fallback] timeout en %s/%s intento %d/%d",
                           provider, model, attempt + 1, max_retries)
        except requests.exceptions.HTTPError as http_err:
            code = http_err.response.status_code if http_err.response is not None else 0
            logger.warning("[fallback] HTTP %d en %s/%s intento %d/%d",
                           code, provider, model, attempt + 1, max_retries)
            if code in _SKIP_HTTP:
                raise GeminiClientError(f"HTTP {code} en {provider}/{model}; no retriable.")
            if code not in _RETRIABLE_HTTP:
                raise GeminiClientError(f"HTTP {code} inesperado en {provider}/{model}.")
            last_err = f"HTTP {code}"
        except requests.exceptions.RequestException:
            last_err = "error de red"
            logger.warning("[fallback] error de red en %s/%s intento %d/%d",
                           provider, model, attempt + 1, max_retries)
        if attempt < max_retries - 1:
            time.sleep(2 ** attempt)  # 1s → 2s → 4s
    raise GeminiClientError(
        f"Agotados {max_retries} intentos en {provider}/{model}: {last_err}."
    )


def call_gemini(system_prompt: str, user_prompt: str) -> dict:
    """
    Cadena Gemini: modelo principal + modelos_respaldo, con reintentos y backoff.
    Inyecta '_modelo_usado' en el dict retornado para el log de auditoría.
    """
    config = load_assistant_config()

    if not config["is_configured"]:
        raise GeminiClientError(
            "La API Key no está configurada. Por favor edita asistente_config.json y coloca tu clave."
        )

    api_key     = config["api_key"]
    temperature = config["temperature"]
    timeout     = config["timeout_seconds"]
    max_retries = config["reintentos_por_modelo"]

    gemini_models = [config["model"]] + list(config["modelos_respaldo"])

    errors = []

    for g_model in gemini_models:
        def _fn(m=g_model):
            return _call_gemini_model(m, api_key, system_prompt, user_prompt, temperature, timeout)
        try:
            raw = _try_with_retries("gemini", g_model, _fn, max_retries)
            parsed = json.loads(_extract_json_object(raw))
            parsed["_modelo_usado"] = f"gemini/{g_model}"
            return _strip_emojis_from_response(parsed)
        except GeminiClientError as e:
            logger.error("[fallback] gemini/%s descartado: %s", g_model, e)
            errors.append(f"gemini/{g_model}")
        except json.JSONDecodeError:
            logger.error("[fallback] gemini/%s: JSON inválido en respuesta", g_model)
            errors.append(f"gemini/{g_model} (JSON inválido)")

    logger.error("[fallback] Cadena Gemini agotada. Modelos probados: %s", ", ".join(errors))
    raise GeminiClientError(
        "El servicio de IA no está disponible en este momento. "
        "Intenta nuevamente en unos segundos."
    )
