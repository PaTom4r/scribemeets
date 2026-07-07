"""Configuracion editable por el usuario: microfono de entrada y carpeta de
guardado. Se persiste en un JSON fuera del repo/instalacion (sobrevive
actualizaciones y reinstalaciones).
"""
import json
from pathlib import Path

SETTINGS_PATH = Path.home() / ".scribemeets" / "settings.json"

DEFAULTS = {"output_dir": None, "microphone": None}


def load():
    if not SETTINGS_PATH.exists():
        return dict(DEFAULTS)
    try:
        data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return dict(DEFAULTS)
    return {**DEFAULTS, **data}


def save(partial):
    current = load()
    current.update(partial)
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_PATH.write_text(json.dumps(current, indent=2), encoding="utf-8")
