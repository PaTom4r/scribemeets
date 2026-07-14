"""Transcripcion local con faster-whisper (CPU, int8)."""
import os

from faster_whisper import WhisperModel

import config

_MODELS = {}


def _get_model(size):
    if size not in _MODELS:
        _MODELS[size] = WhisperModel(
            size, device=config.WHISPER_DEVICE, compute_type=config.WHISPER_COMPUTE,
            cpu_threads=min(os.cpu_count() or 4, 8),
        )
    return _MODELS[size]


def transcribe(wav_path, model_size=None, language=None, vad=None):
    size = model_size or config.WHISPER_MODEL
    language = language if language is not None else config.WHISPER_LANGUAGE
    if language in ("", "auto"):
        language = None  # faster-whisper autodetecta con None, no con "auto"
    vad = config.WHISPER_VAD if vad is None else vad
    model = _get_model(size)
    # beam_size=1 y sin condicionar en el texto previo: ~2x mas rapido en CPU y
    # evita loops de repeticion en audios largos, con perdida marginal en
    # espanol. min_silence 2000ms corta silencios largos sin fragmentar el
    # habla en cada pausa de oracion.
    segments, info = model.transcribe(
        str(wav_path), language=language or None, vad_filter=vad,
        vad_parameters=dict(min_silence_duration_ms=2000),
        beam_size=1, condition_on_previous_text=False,
    )
    segs = []
    for s in segments:
        segs.append({"start": float(s.start), "end": float(s.end), "text": s.text.strip()})
    full = " ".join(s["text"] for s in segs).strip()
    return {
        "language": info.language,
        "duration": float(info.duration),
        "segments": segs,
        "text": full,
    }


def _ts(seconds):
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def to_markdown(result, title):
    lines = [f"# Transcripcion — {title}", ""]
    lines.append(f"- Idioma detectado: `{result['language']}`")
    lines.append(f"- Duracion: {_ts(result['duration'])}")
    lines.append("")
    lines.append("## Texto con marcas de tiempo")
    lines.append("")
    for s in result["segments"]:
        lines.append(f"**[{_ts(s['start'])}]** {s['text']}")
    lines.append("")
    lines.append("## Texto plano")
    lines.append("")
    lines.append(result["text"])
    lines.append("")
    return "\n".join(lines)
