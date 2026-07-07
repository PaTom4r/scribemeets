"""Convencion de nombres aaaammdd_nombre_vN (compartida por todo el proyecto)."""
import re
from datetime import datetime
from pathlib import Path

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def slugify(text: str) -> str:
    text = text.strip().lower()
    text = _SLUG_RE.sub("_", text)
    return text.strip("_") or "reunion"


def next_versioned_path(directory, slug: str, ext: str, when=None) -> Path:
    """Devuelve <dir>/<aaaammdd>_<slug>_vN.<ext> con el N libre mas bajo (>=1)."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    when = when or datetime.now()
    date = when.strftime("%Y%m%d")
    slug = slugify(slug)
    ext = ext.lstrip(".")
    n = 1
    while True:
        candidate = directory / f"{date}_{slug}_v{n}.{ext}"
        if not candidate.exists():
            return candidate
        n += 1


def stem_for(path) -> str:
    """Stem sin la extension, para derivar nombres relacionados (transcripcion/resumen)."""
    return Path(path).stem
