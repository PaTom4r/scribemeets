"""Configuracion central de scribemeets (DRY: una sola fuente de verdad)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RECORDINGS_DIR = ROOT / "recordings"
OUTPUT_DIR = ROOT / "output"

# --- Audio ---
SAMPLE_RATE = 16000          # Whisper espera 16 kHz
BLOCKSIZE = 2048

# --- Transcripcion (faster-whisper, local) ---
# large-v3 = mejor calidad en espanol; se descarga en la 1a corrida real (~1.5 GB).
# Para mayor velocidad en CPU, exporta SCRIBE_WHISPER_MODEL=medium
WHISPER_MODEL = os.getenv("SCRIBE_WHISPER_MODEL", "large-v3")
WHISPER_DEVICE = "cpu"       # GPU Intel Arc no soporta CUDA (ctranslate2)
WHISPER_COMPUTE = os.getenv("SCRIBE_WHISPER_COMPUTE", "int8")
WHISPER_LANGUAGE = os.getenv("SCRIBE_LANG", "es")
WHISPER_VAD = os.getenv("SCRIBE_VAD", "0") == "1"   # filtro de silencio (opcional)

# --- Resumen (Claude) ---
# Backend: "auto" elige CLI (tu plan, sin API key) si no hay ANTHROPIC_API_KEY.
#   auto | cli | api
SUMMARY_BACKEND = os.getenv("SCRIBE_BACKEND", "auto")
# Modelo para el backend API. Estandar del proyecto: Opus 4.8. Override con SCRIBE_ANTHROPIC_MODEL.
ANTHROPIC_MODEL = os.getenv("SCRIBE_ANTHROPIC_MODEL", "claude-opus-4-8")
ANTHROPIC_MAX_TOKENS = 8000
