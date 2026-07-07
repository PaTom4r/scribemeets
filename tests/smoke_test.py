"""Smoke test end-to-end honesto.

Verifica:
  A) Transcripcion: un audio conocido recupera las palabras esperadas.
  B) Captura loopback: reproducir un audio y capturarlo por loopback produce
     audio NO silencioso (RMS sobre umbral).
  C) Resumen: si hay ANTHROPIC_API_KEY, resume un transcrito real y exige
     secciones; si no, marca PENDIENTE (no finge exito).

El audio de prueba (tests/fixtures/known.wav) lo genera el orquestador via SAPI.
Se usa un modelo Whisper pequeno en ingles para verificar el pipeline rapido.
"""
import os
import sys
from pathlib import Path

import numpy as np
import soundcard as sc
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "known.wav"
SMOKE_MODEL = "base.en"   # rapido; solo para verificar el pipeline
EXPECTED = ["test", "launch", "friday", "system", "team", "scribe"]


def _rms(x):
    if x.size == 0:
        return 0.0
    return float(np.sqrt(np.mean(np.square(x))))


def check_transcription():
    from core import transcriber
    res = transcriber.transcribe(FIXTURE, model_size=SMOKE_MODEL, language="en", vad=False)
    text = res["text"].lower()
    hits = [w for w in EXPECTED if w in text]
    ok = len(hits) >= 3
    print(f"  [A] transcripcion='{res['text'][:80]}...'")
    print(f"      coincidencias {hits} -> {'PASS' if ok else 'FAIL'}")
    return ok


def check_loopback_capture(duration_pad=1.0):
    data, sr = sf.read(str(FIXTURE), dtype="float32")
    if data.ndim > 1:
        data = data[:, 0]
    dur = len(data) / sr + duration_pad

    speaker = sc.default_speaker()
    loopback = sc.get_microphone(speaker.name, include_loopback=True)

    import threading
    def _play():
        try:
            speaker.play(data, samplerate=sr)
        except Exception as exc:
            print(f"      aviso reproduccion: {exc}")

    captured = []
    t = threading.Thread(target=_play, daemon=True)
    t.start()
    try:
        with loopback.recorder(samplerate=16000, channels=1, blocksize=2048) as rec:
            n = int(16000 * dur / 2048)
            for _ in range(max(1, n)):
                captured.append(rec.record(numframes=2048))
    except Exception as exc:
        print(f"  [B] captura loopback FAIL: {exc}")
        return False
    t.join(timeout=2)

    audio = np.concatenate(captured, axis=0)[:, 0] if captured else np.zeros(0)
    rms = _rms(audio)
    ok = rms > 1e-3
    print(f"  [B] captura loopback RMS={rms:.5f} -> {'PASS' if ok else 'FAIL (silencio)'}")
    return ok


def check_summary():
    from core import summarizer
    backend = summarizer.resolve_backend()
    if backend is None:
        print("  [C] resumen PENDIENTE: ni ANTHROPIC_API_KEY ni el CLI 'claude' disponibles.")
        return None
    transcript = (
        "Juan: Acordamos lanzar el sistema el viernes. "
        "Maria queda a cargo de avisar a los clientes. "
        "Queda pendiente definir el precio final."
    )
    out = summarizer.summarize(transcript, title="Reunion de prueba")
    low = out.lower()
    ok = len(out) > 40 and ("tarea" in low or "decision" in low or "acuerdo" in low)
    print(f"  [C] resumen via '{backend}' ({len(out)} chars) -> {'PASS' if ok else 'FAIL'}")
    return ok


def main():
    print("== scribemeets smoke test ==")
    if not FIXTURE.exists():
        print(f"FALTA fixture: {FIXTURE}")
        return False
    results = []
    results.append(("transcripcion", check_transcription()))
    results.append(("loopback", check_loopback_capture()))
    results.append(("resumen", check_summary()))

    print("\n== Resultado ==")
    hard_fail = False
    for name, r in results:
        if r is None:
            print(f"  - {name}: PENDIENTE")
        elif r:
            print(f"  - {name}: PASS")
        else:
            print(f"  - {name}: FAIL")
            hard_fail = True
    ok = not hard_fail
    print("\nSMOKE TEST:", "PASS" if ok else "FAIL")
    return ok


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
