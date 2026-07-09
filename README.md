# scribemeets

Graba una reunión (audio del sistema + micrófono), la transcribe **localmente** y la
resume con Claude. Privado por diseño: el audio nunca sale de tu PC; solo el texto del
transcrito viaja a la API para el resumen.

## Instalación (Windows)

**[⬇️ Descargar instalador](https://github.com/osmanbelgrano/scribemeets/releases/latest/download/ScribeMeetsSetup.exe)**
— no requiere Python ni configurar nada a mano.

Al abrir ScribeMeets por primera vez, un asistente de bienvenida te deja elegir la
carpeta donde se guardan grabaciones/transcripciones/resúmenes, elegir y **probar tu
micrófono** (graba 2 segundos reales y confirma que capta audio), **probar la captura
de audio del sistema** (reproduce un tono corto por tus parlantes/audífonos y confirma
que se captura por loopback), te guía para conectar tu propia suscripción de Claude
Code (`claude -p`, sin cobro por token), y verifica que todo funcione en tu equipo
antes de mostrar el widget flotante.

Clic derecho sobre la pastilla para cambiar el título de la reunión o el **micrófono**
de entrada (por si tu equipo tiene más de uno). El botón **✕** cierra la app.

## Estado (verificado el 2026-06-25)

| Etapa | Estado | Cómo se verificó |
|---|---|---|
| Captura loopback + micrófono | ✅ Verificado | Smoke test: reprodujo un audio y lo capturó por loopback (RMS=0.083, no silencio) |
| Transcripción local (faster-whisper) | ✅ Verificado | Smoke test: transcribió un audio conocido y recuperó las palabras esperadas |
| Resumen con Claude | ✅ Verificado (vía tu plan mensual) | Generó un resumen estructurado con `claude -p` (Claude Code), sin API key |
| CLI (`record`/`transcribe`/`summarize`/`run`/`verify`) | ✅ Verificado | `--help` y dispatch funcionan |

> Honestidad: todo lo marcado ✅ se ejecutó de verdad en este equipo, incluido el resumen
> usando tu suscripción de Claude Code (sin API key). La API de Anthropic queda como opción.

## Requisitos

- Windows + Python 3.13 (ya instalado), entorno en `.venv/` (ya creado).
- Todo lo demás está en `requirements.txt` (ya instalado en `.venv`).

## Uso

Desde la carpeta `scribemeets`, usando el Python del entorno:

```powershell
$py = ".\.venv\Scripts\python.exe"

# 1) Grabar una reunión (graba hasta que presiones ENTER)
& $py scribemeets.py record --title "kickoff_cliente"

# 2) Transcribir (la 1a vez descarga large-v3-turbo, ~1.6 GB)
& $py scribemeets.py transcribe recordings\20260625_kickoff_cliente_v1.wav

# 3) Resumir (usa tu plan via Claude Code; o la API si defines ANTHROPIC_API_KEY)
& $py scribemeets.py summarize output\20260625_kickoff_cliente_v1_transcripcion_v1.md

# Todo encadenado:
& $py scribemeets.py run --title "kickoff_cliente"

# Verificación end-to-end:
& $py scribemeets.py verify

# Widget flotante (pastilla arrastrable, encadena record->transcribe->resumen):
& $py scribemeets.py widget
```

Salidas (convención `aaaammdd_nombre_vn`):
```
recordings\AAAAMMDD_<titulo>_vN.wav
output\AAAAMMDD_<titulo>_transcripcion_vN.md
output\AAAAMMDD_<titulo>_resumen_vN.md
```

## El resumen y tu cuenta de Claude

El resumidor elige backend automáticamente:

- **Por defecto (sin API key):** usa **Claude Code** (`claude -p`) → consume tu **plan mensual**,
  sin cobro por token. Funciona porque ya tienes Claude Code instalado y logueado.
- **Si defines `ANTHROPIC_API_KEY`:** usa la API de Anthropic (cobro por token).

Forzar uno u otro: `SCRIBE_BACKEND=cli` o `SCRIBE_BACKEND=api`.

> Privacidad: en ambos casos el **texto** del transcrito viaja a Anthropic. El audio nunca sale
> del PC. Para 100% local (texto incluido) se puede añadir un modelo local (Ollama) — no en v1.

## Configuración (variables de entorno)

| Variable | Default | Para qué |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | Opcional. Con clave usa la API; sin clave, tu plan vía Claude Code |
| `SCRIBE_BACKEND` | `auto` | `cli` (tu plan) · `api` (clave) · `auto` elige |
| `SCRIBE_WHISPER_MODEL` | `large-v3-turbo` | `large-v3` para máxima calidad (mucho más lento en CPU) |
| `SCRIBE_LANG` | `es` | Idioma de la transcripción (`en`, `auto`, etc.) |
| `SCRIBE_ANTHROPIC_MODEL` | `claude-opus-4-8` | `claude-sonnet-4-6` para abaratar el resumen |
| `SCRIBE_VAD` | `1` | `0` desactiva el filtro de silencios (más lento, transcribe todo) |

## Limitaciones conocidas (v1)

- **Sin diarización:** no distingue quién habló.
- **CPU, no GPU:** la GPU Intel Arc no tiene CUDA; la transcripción corre en CPU (modo batch).
  Con `large-v3-turbo` + filtro de silencios, una reunión de 1 h tarda ~10-15 min en un
  laptop de 8 núcleos (con el antiguo `large-v3` podía tardar más que la reunión misma).
- **Deriva de reloj:** en sesiones muy largas (>~1 h), los dos streams pueden desfasarse
  levemente al mezclarse a un solo WAV.

## Estructura

```
scribemeets/
  PRD.md            # producto, metodología y Definition of Done
  config.py         # configuración central (DRY)
  scribemeets.py    # CLI
  widget.py         # widget flotante (pastilla arrastrable/minimizable)
  core/
    naming.py       # convención aaaammdd_nombre_vn
    recorder.py     # captura loopback + micrófono
    transcriber.py  # faster-whisper local
    summarizer.py   # resumen con Claude
    onboarding.py   # asistente de primera vez (conecta Claude Code, carpeta)
    settings.py     # preferencias del usuario (microfono, carpeta) en ~/.scribemeets/
  packaging/
    scribemeets.spec  # PyInstaller (bundle onedir)
    installer.iss     # Inno Setup (instalador Windows)
  tests/
    smoke_test.py   # verificación end-to-end
```
