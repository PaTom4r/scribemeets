"""Checks del grabador sin hardware: prueban que el audio se escribe a disco
DURANTE la captura (sobrevive a un crash) y que la mezcla final al detener es
correcta. Corre con `python tests/test_recorder.py` (sin pytest)."""
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from core import recorder

BLOCK = np.full((config.BLOCKSIZE, 1), 0.5, dtype=np.float32)


class _FakeRec:
    """Grabador falso: entrega bloques fijos y detiene tras `stop_after` lecturas."""
    def __init__(self, stop_event, stop_after):
        self._stop = stop_event
        self._n = stop_after
        self._c = 0

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def record(self, numframes):
        self._c += 1
        if self._c >= self._n:
            self._stop.set()
        return BLOCK


class _FakeDevice:
    def __init__(self, stop_event, stop_after):
        self._stop = stop_event
        self._n = stop_after

    def recorder(self, samplerate, channels, blocksize):
        return _FakeRec(self._stop, self._n)


class _SleepRec:
    """Grabador falso que entrega bloques en tiempo real (como un device fisico):
    cada fuente captura en paralelo hasta que record() setea el stop por duracion,
    sin que una corte a la otra."""
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def record(self, numframes):
        time.sleep(0.003)
        return BLOCK


class _SleepDevice:
    def recorder(self, samplerate, channels, blocksize):
        return _SleepRec()


def test_capture_streams_to_disk():
    """El audio queda en disco apenas se captura: si paramos aca (simulando un
    crash antes de mezclar), el temporal ya tiene lo grabado."""
    import threading
    with tempfile.TemporaryDirectory() as d:
        part = Path(d) / "cap.part-sys.wav"
        stop = threading.Event()
        errors = []
        recorder._capture(_FakeDevice(stop, stop_after=3), 16000, stop, part, errors)
        assert part.exists(), "el temporal no se creo en disco"
        data, sr = sf.read(str(part), dtype="float32")
        assert sr == 16000
        assert data.shape[0] == 3 * config.BLOCKSIZE, data.shape
        assert errors == [], errors
    print("[OK] _capture escribe a disco durante la grabacion (a prueba de crash)")


def test_merge_pads_shorter_and_cleans_up():
    """La mezcla conserva la fuente larga, rellena la corta y borra los temporales."""
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        sys_part = d / "m.part-sys.wav"
        mic_part = d / "m.part-mic.wav"
        out = d / "m.wav"
        sf.write(str(sys_part), np.full(100, 0.5, np.float32), 16000, subtype="FLOAT")
        sf.write(str(mic_part), np.full(30, 0.5, np.float32), 16000, subtype="FLOAT")

        mix_n, sys_n, mic_n = recorder._merge_parts(sys_part, mic_part, out, 16000)
        assert (mix_n, sys_n, mic_n) == (100, 100, 30), (mix_n, sys_n, mic_n)
        assert out.exists()
        assert not sys_part.exists() and not mic_part.exists(), "no se limpiaron los temporales"

        mix, sr = sf.read(str(out), dtype="float32")
        assert sr == 16000 and mix.shape[0] == 100
        # 0..30: sistema+mic (0.5*0.8 + 0.5*0.9 = 0.85); 30..100: solo sistema (0.4)
        assert abs(float(mix[10]) - 0.85) < 1e-3, mix[10]
        assert abs(float(mix[50]) - 0.40) < 1e-3, mix[50]
    print("[OK] _merge_parts mezcla, rellena la fuente corta y limpia los temporales")


def test_record_end_to_end_with_fake_devices():
    """record() completo con dispositivos falsos: produce el WAV final, reporta
    ambas fuentes y no deja temporales."""
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "20260716_reunion_v1.wav"
        orig = recorder._resolve_devices
        recorder._resolve_devices = lambda: (_SleepDevice(), _SleepDevice())
        try:
            info = recorder.record(out, duration=0.15)
        finally:
            recorder._resolve_devices = orig
        assert Path(info["path"]).exists()
        assert info["system_captured"] and info["mic_captured"], info
        assert info["errors"] == [], info["errors"]
        assert not (out.with_name(out.stem + ".part-sys.wav")).exists()
        assert not (out.with_name(out.stem + ".part-mic.wav")).exists()
    print("[OK] record() end-to-end: WAV final ok, ambas fuentes, sin temporales colgando")


def test_retry_after_crash_preserves_orphan():
    """Reintentar la misma reunion tras un crash NO destruye el audio del
    temporal huerfano: se aparta como .crash-*.wav antes de regrabar."""
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        out = d / "20260716_reunion_v1.wav"
        orphan = out.with_name(out.stem + ".part-sys.wav")
        sf.write(str(orphan), np.full(5 * config.BLOCKSIZE, 0.3, np.float32), 16000, subtype="FLOAT")

        orig = recorder._resolve_devices
        recorder._resolve_devices = lambda: (_SleepDevice(), _SleepDevice())
        try:
            recorder.record(out, duration=0.12)
        finally:
            recorder._resolve_devices = orig

        crash_files = list(d.glob("*.crash-*.wav"))
        assert len(crash_files) == 1, crash_files
        data, _ = sf.read(str(crash_files[0]), dtype="float32")
        assert data.shape[0] == 5 * config.BLOCKSIZE, data.shape
        assert abs(float(data[0]) - 0.3) < 1e-3
    print("[OK] reintento tras crash preserva el temporal huerfano (no lo destruye)")


def main():
    test_capture_streams_to_disk()
    test_merge_pads_shorter_and_cleans_up()
    test_record_end_to_end_with_fake_devices()
    test_retry_after_crash_preserves_orphan()
    print("\nTodos los checks del grabador PASARON.")
    return True


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
