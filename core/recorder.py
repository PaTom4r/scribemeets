"""Captura de audio: loopback del sistema (los demas) + microfono (tu voz).

Usa WASAPI loopback via soundcard (sin cable virtual). Mezcla a WAV 16 kHz mono.
"""
import threading
import time

import numpy as np
import soundcard as sc
import soundfile as sf

import config


RMS_SILENCE_THRESHOLD = 1e-3


def list_devices():
    """Devuelve (nombre_speaker_loopback, nombre_microfono) para diagnostico."""
    speaker = sc.default_speaker()
    try:
        mic = sc.default_microphone()
        mic_name = mic.name
    except Exception:
        mic_name = None
    return speaker.name, mic_name


def list_microphone_names():
    """Nombres de los microfonos fisicos disponibles (sin loopback)."""
    return [m.name for m in sc.all_microphones()]


def _rms(arr):
    if arr.size == 0:
        return 0.0
    return float(np.sqrt(np.mean(np.square(arr))))


def measure_microphone_rms(mic_name=None, seconds=2.0, samplerate=None):
    """Graba `seconds` desde el microfono indicado (o el default) y devuelve
    su RMS, para confirmar que el microfono elegido capta audio real."""
    samplerate = samplerate or config.SAMPLE_RATE
    device = sc.get_microphone(mic_name) if mic_name else sc.default_microphone()
    with device.recorder(samplerate=samplerate, channels=1, blocksize=config.BLOCKSIZE) as rec:
        data = rec.record(numframes=int(samplerate * seconds))
    arr = data[:, 0] if data.ndim > 1 else data
    return _rms(arr.astype(np.float32))


def measure_loopback_rms(seconds=2.5, samplerate=None):
    """Reproduce un tono de prueba por el altavoz por defecto y lo captura por
    loopback al mismo tiempo; devuelve el RMS capturado. Confirma que la
    captura de audio del sistema funciona, sin depender de un video externo."""
    samplerate = samplerate or config.SAMPLE_RATE
    speaker = sc.default_speaker()
    loopback = sc.get_microphone(speaker.name, include_loopback=True)

    t = np.linspace(0, seconds, int(samplerate * seconds), endpoint=False)
    tone = (0.3 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)

    def _play():
        try:
            speaker.play(tone, samplerate=samplerate)
        except Exception:
            pass

    player = threading.Thread(target=_play, daemon=True)
    player.start()
    with loopback.recorder(samplerate=samplerate, channels=1, blocksize=config.BLOCKSIZE) as rec:
        data = rec.record(numframes=int(samplerate * seconds))
    player.join(timeout=2)

    arr = data[:, 0] if data.ndim > 1 else data
    return _rms(arr.astype(np.float32))


def _resolve_devices():
    speaker = sc.default_speaker()
    loopback = sc.get_microphone(speaker.name, include_loopback=True)
    mic_name = config.MIC_NAME
    try:
        mic = sc.get_microphone(mic_name) if mic_name else sc.default_microphone()
    except Exception:
        # El microfono configurado ya no existe (desconectado, etc.) -> default.
        try:
            mic = sc.default_microphone()
        except Exception:
            mic = None
    return loopback, mic


def _capture(device, samplerate, stop_event, store):
    try:
        with device.recorder(samplerate=samplerate, channels=1,
                             blocksize=config.BLOCKSIZE) as rec:
            while not stop_event.is_set():
                store.append(rec.record(numframes=config.BLOCKSIZE))
    except Exception as exc:  # se reporta, no se traga en silencio
        store.append(("__error__", str(exc)))


def _stack(store):
    chunks = [c for c in store if isinstance(c, np.ndarray)]
    errors = [c[1] for c in store if isinstance(c, tuple)]
    if not chunks:
        return np.zeros(0, dtype=np.float32), errors
    arr = np.concatenate(chunks, axis=0)
    if arr.ndim > 1:
        arr = arr[:, 0]
    return arr.astype(np.float32), errors


def _mix(a, b):
    if a.size == 0 and b.size == 0:
        raise RuntimeError("No se capturo audio de ninguna fuente.")
    if a.size == 0:
        return np.clip(b, -1.0, 1.0)
    if b.size == 0:
        return np.clip(a, -1.0, 1.0)
    # Rellenar con silencio la fuente mas corta (si un dispositivo murio a
    # mitad de reunion, se conserva todo lo que la otra fuente si capturo).
    n = max(a.size, b.size)
    a = np.pad(a, (0, n - a.size))
    b = np.pad(b, (0, n - b.size))
    mix = a * 0.8 + b * 0.9
    peak = float(np.max(np.abs(mix)))
    if peak > 1.0:
        mix = mix / peak
    return np.clip(mix, -1.0, 1.0)


def record(out_path, duration=None, samplerate=None, stop_event=None):
    """Graba hasta ENTER (duration=None), por `duration` segundos, o hasta que se
    active `stop_event` (uso programatico, p.ej. desde el widget). Escribe WAV mono."""
    samplerate = samplerate or config.SAMPLE_RATE
    loopback, mic = _resolve_devices()
    stop = stop_event or threading.Event()
    sys_store, mic_store = [], []

    threads = [threading.Thread(target=_capture,
                                args=(loopback, samplerate, stop, sys_store), daemon=True)]
    if mic is not None:
        threads.append(threading.Thread(target=_capture,
                                        args=(mic, samplerate, stop, mic_store), daemon=True))
    for t in threads:
        t.start()

    try:
        if stop_event is not None:
            stop.wait()
        elif duration is None:
            print("Grabando reunion... presiona ENTER para detener.")
            input()
        else:
            time.sleep(duration)
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        for t in threads:
            t.join(timeout=2)

    sys_audio, sys_err = _stack(sys_store)
    mic_audio, mic_err = _stack(mic_store)
    mix = _mix(sys_audio, mic_audio)
    sf.write(str(out_path), mix, samplerate, subtype="PCM_16")
    return {
        "path": str(out_path),
        "seconds": round(mix.size / samplerate, 1),
        "system_captured": sys_audio.size > 0,
        "mic_captured": mic_audio.size > 0,
        "errors": sys_err + mic_err,
    }
