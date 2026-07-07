# PRD — scribemeets

> Software personal para capturar el audio del PC (reunión) + micrófono, transcribirlo
> localmente y resumirlo con Claude. Privado por diseño: el audio nunca sale del computador.

**Estado:** en ejecución autónoma · **Owner:** hypersticion · **Fecha inicio:** 2026-06-25

---

## 1. Problema

Las reuniones generan decisiones, acuerdos y tareas que se pierden o cuestan recuperar.
Las apps existentes (Otter, Fireflies, tldv) suben el audio a la nube de terceros. Para
reuniones de negocio sensibles se requiere una herramienta **local, gratuita y propia**.

## 2. Objetivo

CLI única (`scribemeets`) que grabe una reunión, la transcriba localmente y entregue un
resumen estructurado en Markdown, con salidas nombradas según el estándar `aaaammdd_nombre_vn`.

## 3. Alcance (v1)

| Incluye | No incluye (v1) |
|---|---|
| Captura loopback (sistema) + micrófono, mezcla a WAV 16 kHz mono | Tiempo real / streaming en vivo |
| Transcripción local con faster-whisper | Diarización (quién dijo qué) |
| Resumen con Claude (Opus 4.8) | UI gráfica |
| Salidas con convención `aaaammdd_nombre_vn` | Multi-idioma simultáneo |
| Smoke test end-to-end | Integración con calendario |

## 4. Arquitectura

```
[record]            [transcribe]              [summarize]
loopback + mic  →   faster-whisper (local) →  Claude (anthropic SDK)
   ↓ mezcla            ↓ texto + timestamps      ↓ Markdown estructurado
WAV 16k mono        ..._transcripcion_vN.md   ..._resumen_vN.md
        └──────────────── scribemeets run ────────────────┘
```

- **Captura:** `soundcard` (WASAPI loopback en Windows, sin cable virtual) + `soundfile`.
- **Transcripción:** `faster-whisper` en CPU (`int8`). Modelo por defecto `large-v3` (ES).
- **Resumen:** SDK `anthropic`, modelo `claude-opus-4-8`, adaptive thinking.

## 5. Definición de Hecho (Definition of Done) — meta técnica

El sistema se considera **funcional y listo** cuando:

1. `scribemeets record` graba loopback + micrófono y produce un WAV 16 kHz mono.
2. `scribemeets transcribe <wav>` genera transcripción con marcas de tiempo (local).
3. `scribemeets summarize <transcripción>` genera resumen con secciones
   **Decisiones / Acuerdos / Tareas (con responsable) / Pendientes**.
4. `scribemeets run` encadena las tres etapas; las salidas siguen `aaaammdd_nombre_vn`.
5. `scribemeets verify` (smoke test automatizado) demuestra **end-to-end**:
   - la captura loopback produce audio **no silencioso** (RMS sobre umbral), y
   - la transcripción de un audio conocido **recupera el contenido esperado**.

**Backend de resumen:** funciona **sin API key** usando Claude Code (`claude -p`, tu plan
mensual); si defines `ANTHROPIC_API_KEY` usa la API de Anthropic. El smoke test verifica el
resumen real con el backend disponible. **Verificado vía suscripción el 2026-06-25.**

## 6. Metodología de ejecución autónoma

Ejecución por fases con **compuertas de verificación** (no se avanza sin verificar). DRY:
`config.py` central + `core/naming.py` compartido. Honestidad: los tests afirman contenido
real, no que "debería" funcionar.

| Fase | Entregable | Compuerta de verificación |
|---|---|---|
| 0 · Andamiaje | estructura, venv, requirements, PRD, README | `python -c "import ..."` de cada módulo |
| 1 · Captura | `core/recorder.py` | enumera dispositivos; graba loopback de un audio reproducido y confirma no-silencio |
| 2 · Transcripción | `core/transcriber.py` | transcribe WAV conocido; el texto contiene las palabras esperadas |
| 3 · Resumen | `core/summarizer.py` | resumen real si hay key; estructural si no, marcado PENDIENTE |
| 4 · Orquestación | `scribemeets.py` (CLI) | `record`/`transcribe`/`summarize`/`run`/`verify` responden |
| 5 · Verificación | `tests/smoke_test.py` + README honesto | smoke test PASS end-to-end; README declara qué está verificado |

Principios: comprender antes de ejecutar · lo más simple que funcione · sin abstracciones
sin razón · explicitar supuestos y riesgos · progreso real sobre perfección.

## 7. Supuestos y riesgos

- **CPU, no GPU:** la GPU es Intel Arc (sin CUDA) → transcripción en CPU, modo batch. Aceptable.
- **Modelo grande:** `large-v3` se descarga en la primera transcripción real (~1.5 GB). El
  smoke test usa un modelo pequeño en inglés para verificar el pipeline rápido.
- **Deriva de reloj:** en sesiones muy largas (>~1 h) los dos streams pueden desfasarse
  levemente al mezclar. Aceptable para uso personal; documentado.
- **Privacidad:** audio 100% local; solo el texto del transcrito viaja a Claude para resumir.

## 8. Salidas

```
recordings/  20260625_reunion_v1.wav
output/      20260625_reunion_v1_transcripcion.md
output/      20260625_reunion_v1_resumen.md
```
