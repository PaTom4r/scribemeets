"""Resumen de la reunion con Claude.

Dos backends, elegidos automaticamente:
  - "cli": usa tu Claude Code (`claude -p`) -> tu plan mensual, sin API key.
  - "api": usa el SDK `anthropic` -> requiere ANTHROPIC_API_KEY (cobro por token).

Override explicito con la variable de entorno SCRIBE_BACKEND = cli | api.
En ambos casos el texto del transcrito viaja a los servidores de Anthropic.
Para 100% local, ver backend Ollama (no incluido en v1).
"""
import os
import shutil
import subprocess

import config

SYSTEM_PROMPT = (
    "Eres un asistente que resume reuniones de negocio en espanol neutro. "
    "Produces resumenes accionables, sin relleno ni vanagloria. Si algo no consta "
    "en la transcripcion, no lo inventes: omitelo o marcalo como 'no especificado'."
)

USER_TEMPLATE = """Resume la siguiente reunion. Devuelve SOLO Markdown con estas secciones,
en este orden, omitiendo una seccion si no hay contenido real para ella:

## Resumen ejecutivo
(2-4 frases)

## Decisiones
- decision concreta

## Acuerdos
- acuerdo entre partes

## Tareas
- [ ] tarea — **Responsable:** nombre — **Plazo:** fecha o 'no especificado'

## Pendientes / Temas abiertos
- tema sin cerrar

Titulo de la reunion: {title}

Transcripcion:
\"\"\"
{transcript}
\"\"\"
"""


def _claude_available():
    for name in ("claude", "claude.cmd", "claude.exe"):
        if shutil.which(name):
            return True
    return False


def resolve_backend(backend=None):
    """Devuelve 'cli', 'api' o None segun lo disponible."""
    backend = backend or config.SUMMARY_BACKEND
    if backend in ("cli", "api"):
        return backend
    # auto
    if os.getenv("ANTHROPIC_API_KEY"):
        return "api"
    if _claude_available():
        return "cli"
    return None


def _user_prompt(transcript_text, title):
    return USER_TEMPLATE.format(title=title, transcript=transcript_text)


def _summarize_api(transcript_text, title, model=None):
    import anthropic
    client = anthropic.Anthropic()
    model = model or config.ANTHROPIC_MODEL
    parts = []
    with client.messages.stream(
        model=model,
        max_tokens=config.ANTHROPIC_MAX_TOKENS,
        system=SYSTEM_PROMPT,
        thinking={"type": "adaptive"},
        messages=[{"role": "user", "content": _user_prompt(transcript_text, title)}],
    ) as stream:
        final = stream.get_final_message()
    for block in final.content:
        if block.type == "text":
            parts.append(block.text)
    return "".join(parts).strip()


def _summarize_cli(transcript_text, title, model=None):
    # Prompt completo (system + instrucciones + transcripcion) por stdin.
    prompt = SYSTEM_PROMPT + "\n\n" + _user_prompt(transcript_text, title)
    base = ["claude", "-p"]
    model = model or os.getenv("SCRIBE_CLI_MODEL")
    if model:
        base += ["--model", model]
    # En Windows `claude` es un .cmd/.ps1: invocar via cmd /c para resolverlo bien.
    cmd = (["cmd", "/c"] + base) if os.name == "nt" else base
    # CREATE_NO_WINDOW: desde el .exe (GUI) cada subprocess de consola abre una
    # ventana negra sobre el widget si no se pide lo contrario.
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    proc = subprocess.run(
        cmd, input=prompt, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=300, creationflags=flags,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"claude -p fallo (code {proc.returncode}): {proc.stderr.strip()[:300]}")
    return proc.stdout.strip()


def summarize(transcript_text, title="Reunion", backend=None, model=None):
    chosen = resolve_backend(backend)
    if chosen == "api":
        return _summarize_api(transcript_text, title, model=model)
    if chosen == "cli":
        return _summarize_cli(transcript_text, title, model=model)
    raise RuntimeError(
        "No hay backend de resumen disponible: ni ANTHROPIC_API_KEY ni el CLI 'claude'. "
        "Instala/loguea Claude Code, o define ANTHROPIC_API_KEY."
    )


def to_markdown(summary_text, title):
    return f"# Resumen — {title}\n\n{summary_text}\n"
