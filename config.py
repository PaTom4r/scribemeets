"""Configuracion central de scribemeets (DRY: una sola fuente de verdad)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _output_base():
    from core import settings
    custom = settings.load().get("output_dir")
    return Path(custom) if custom else ROOT


def __getattr__(name):
    # RECORDINGS_DIR/OUTPUT_DIR/MIC_NAME se resuelven en cada acceso (no al
    # importar) para que un cambio guardado desde el widget/onboarding
    # aplique de inmediato, sin reiniciar la app. Default: carpeta del repo
    # (uso desde CLI/fuente) si el usuario no configuro una carpeta propia.
    if name == "RECORDINGS_DIR":
        return _output_base() / "recordings"
    if name == "OUTPUT_DIR":
        return _output_base() / "output"
    if name == "MIC_NAME":
        from core import settings
        return settings.load().get("microphone")
    raise AttributeError(name)

# --- Audio ---
SAMPLE_RATE = 16000          # Whisper espera 16 kHz
BLOCKSIZE = 2048

# --- Transcripcion (faster-whisper, local) ---
# large-v3-turbo = casi la misma calidad en espanol que large-v3 pero con el
# decoder 8x mas chico (~5x mas rapido en CPU); se descarga en la 1a corrida
# real (~1.6 GB). Para volver al modelo antiguo: SCRIBE_WHISPER_MODEL=large-v3
WHISPER_MODEL = os.getenv("SCRIBE_WHISPER_MODEL", "large-v3-turbo")
WHISPER_DEVICE = "cpu"       # GPU Intel Arc no soporta CUDA (ctranslate2)
WHISPER_COMPUTE = os.getenv("SCRIBE_WHISPER_COMPUTE", "int8")
WHISPER_LANGUAGE = os.getenv("SCRIBE_LANG", "es")
# Filtro de silencio (Silero VAD): las reuniones son 30-60% silencio; saltarlo
# acelera en esa proporcion y evita alucinaciones de Whisper en tramos mudos.
WHISPER_VAD = os.getenv("SCRIBE_VAD", "1") == "1"

# --- Resumen (Claude) ---
# Backend: "auto" elige CLI (tu plan, sin API key) si no hay ANTHROPIC_API_KEY.
#   auto | cli | api
SUMMARY_BACKEND = os.getenv("SCRIBE_BACKEND", "auto")
# Modelo para el backend API. Estandar del proyecto: Opus 4.8. Override con SCRIBE_ANTHROPIC_MODEL.
ANTHROPIC_MODEL = os.getenv("SCRIBE_ANTHROPIC_MODEL", "claude-opus-4-8")
ANTHROPIC_MAX_TOKENS = 8000
