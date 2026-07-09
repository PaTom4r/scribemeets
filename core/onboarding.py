"""Onboarding: wizard de primera vez que conecta la suscripcion de Claude Code
del usuario, prueba el microfono y el audio del sistema, y detecta problemas
conocidos (Claude Code ausente/sin sesion, Smart App Control bloqueando
faster-whisper) antes de abrir la pastilla flotante.
"""
import os
import queue
import shutil
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog

from core import settings

MARKER = Path.home() / ".scribemeets" / "onboarded"

BG = "#1e1e1e"
BG_HOVER = "#2b2b2b"
FG = "#e6e6e6"
ACCENT = "#4a90d9"

SAC_ERROR_HINTS = ("control de aplicaciones", "code integrity", "dll load failed")

DEFAULT_MIC_LABEL = "(predeterminado del sistema)"

NPM_INSTALL_CMD = "winget install -e --id OpenJS.NodeJS.LTS"


def already_onboarded():
    return MARKER.exists()


def mark_onboarded():
    MARKER.parent.mkdir(parents=True, exist_ok=True)
    MARKER.write_text("ok", encoding="utf-8")


def _claude_available():
    return any(shutil.which(n) for n in ("claude", "claude.cmd", "claude.exe"))


def _npm_available():
    return any(shutil.which(n) for n in ("npm", "npm.cmd"))


# Sin esto, cada subprocess de consola lanzado desde el .exe (GUI) abre una
# ventana negra visible durante el wizard.
_NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def _install_claude_code():
    """Corre 'npm install -g @anthropic-ai/claude-code'. Devuelve (ok, detalle)."""
    cmd = ["cmd", "/c", "npm", "install", "-g", "@anthropic-ai/claude-code"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180,
                              creationflags=_NO_WINDOW)
        if proc.returncode == 0:
            return True, proc.stdout.strip()
        return False, (proc.stderr or proc.stdout).strip()
    except Exception as exc:
        return False, str(exc)


def _claude_logged_in():
    cmd = ["cmd", "/c", "claude", "-p", "responde solo con OK"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30,
                              creationflags=_NO_WINDOW)
        return proc.returncode == 0 and len(proc.stdout.strip()) > 0
    except Exception:
        return False


def _whisper_import_error():
    """None si importa bien; el mensaje de error si falla (p.ej. Smart App Control)."""
    try:
        from faster_whisper import WhisperModel  # noqa: F401
        return None
    except Exception as exc:
        return str(exc)


class Wizard:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Bienvenido a ScribeMeets")
        self.root.configure(bg=BG)
        self.root.geometry("460x360")
        self.root.attributes("-topmost", True)
        self._events = queue.Queue()

        self.body = tk.Frame(self.root, bg=BG, padx=20, pady=16)
        self.body.pack(fill="both", expand=True)

        self.title_lbl = tk.Label(self.body, text="", fg=FG, bg=BG,
                                   font=("Segoe UI", 12, "bold"), justify="left", anchor="w")
        self.title_lbl.pack(fill="x")

        self.msg_lbl = tk.Label(self.body, text="", fg=FG, bg=BG, font=("Segoe UI", 9),
                                 justify="left", anchor="w", wraplength=420)
        self.msg_lbl.pack(fill="x", pady=(8, 12))

        self.extra = tk.Frame(self.body, bg=BG)
        self.extra.pack(fill="both", expand=True)

        self.btn_row = tk.Frame(self.body, bg=BG)
        self.btn_row.pack(fill="x", side="bottom")

        self._step_welcome()

    # ---------- Helpers de UI ----------
    def _button(self, parent, text, command, primary=False):
        return tk.Button(parent, text=text, command=command,
                          bg=ACCENT if primary else BG_HOVER, fg="white" if primary else FG,
                          relief="flat", bd=0, activebackground="#3a3a3a",
                          font=("Segoe UI", 9), padx=10, pady=4, cursor="hand2")

    def _clear_buttons(self):
        for w in self.btn_row.winfo_children():
            w.destroy()

    def _clear_extra(self):
        for w in self.extra.winfo_children():
            w.destroy()

    def _reset_step(self):
        self._clear_buttons()
        self._clear_extra()

    def _poll(self):
        try:
            kind, payload = self._events.get_nowait()
        except queue.Empty:
            self.root.after(150, self._poll)
            return
        {
            "session": self._session_result,
            "transcribe": self._transcribe_result,
            "mic": self._mic_result,
            "loopback": self._loopback_result,
            "install_claude": self._install_claude_result,
        }[kind](payload)

    # ---------- Paso 1: Bienvenida ----------
    def _step_welcome(self):
        self._reset_step()
        self.title_lbl.config(text="Bienvenido a ScribeMeets")
        self.msg_lbl.config(text=(
            "Graba reuniones (sistema + microfono), las transcribe localmente y las "
            "resume con Claude.\n\nPrivado por diseno: el audio nunca sale de tu PC. "
            "Solo el texto transcrito viaja a Anthropic para generar el resumen."
        ))
        self._button(self.btn_row, "Continuar", self._step_folder, primary=True).pack(side="right")

    # ---------- Paso 2: Carpeta de guardado ----------
    def _step_folder(self):
        self._reset_step()
        self.title_lbl.config(text="Carpeta de guardado")
        self._folder_choice = settings.load().get("output_dir") or str(Path.home() / "ScribeMeets")
        self._render_folder_msg()
        self._button(self.btn_row, "Elegir otra carpeta...", self._pick_folder).pack(side="left")
        self._button(self.btn_row, "Continuar", self._confirm_folder, primary=True).pack(side="right")

    def _render_folder_msg(self):
        self.msg_lbl.config(text=(
            "Las grabaciones, transcripciones y resumenes se guardaran en:\n\n"
            f"{self._folder_choice}\n\n"
            "Puedes elegir otra carpeta o dejar la sugerida."
        ))

    def _pick_folder(self):
        chosen = filedialog.askdirectory(title="Elegir carpeta de guardado", parent=self.root)
        if chosen:
            self._folder_choice = chosen
            self._render_folder_msg()

    def _confirm_folder(self):
        settings.save({"output_dir": self._folder_choice})
        self._step_microphone()

    # ---------- Paso 3: Elegir y probar microfono ----------
    def _step_microphone(self):
        self._reset_step()
        self.title_lbl.config(text="Elegir y probar tu microfono")
        from core import recorder
        try:
            self._mic_names = recorder.list_microphone_names()
        except Exception:
            self._mic_names = []

        current = settings.load().get("microphone")
        initial = current if current in self._mic_names else DEFAULT_MIC_LABEL
        self._mic_var = tk.StringVar(value=initial)

        self.msg_lbl.config(text=(
            "Elige el microfono que vas a usar y presiona Probar. Cuando se te "
            "indique, habla o haz un sonido durante 2 segundos."
        ))
        for opt in [DEFAULT_MIC_LABEL] + self._mic_names:
            tk.Radiobutton(
                self.extra, text=opt, variable=self._mic_var, value=opt, fg=FG, bg=BG,
                selectcolor=BG_HOVER, activebackground=BG, activeforeground=FG,
                font=("Segoe UI", 9), anchor="w", justify="left",
            ).pack(fill="x", anchor="w")

        self._button(self.btn_row, "Saltar por ahora", self._step_system_audio).pack(side="left")
        self._button(self.btn_row, "Probar microfono", self._test_microphone, primary=True).pack(side="right")

    def _test_microphone(self):
        chosen = self._mic_var.get()
        mic_name = None if chosen == DEFAULT_MIC_LABEL else chosen
        self._reset_step()
        self.title_lbl.config(text="Probando microfono...")
        self.msg_lbl.config(text="Habla o haz un sonido ahora (2 segundos)...")

        def worker():
            from core import recorder
            try:
                rms = recorder.measure_microphone_rms(mic_name=mic_name, seconds=2.0)
                self._events.put(("mic", (True, rms, mic_name)))
            except Exception as exc:
                self._events.put(("mic", (False, str(exc), mic_name)))

        threading.Thread(target=worker, daemon=True).start()
        self._poll()

    def _mic_result(self, payload):
        ok, value, mic_name = payload
        from core import recorder
        self._reset_step()
        if ok and value > recorder.RMS_SILENCE_THRESHOLD:
            settings.save({"microphone": mic_name})
            self.title_lbl.config(text="Microfono OK")
            self.msg_lbl.config(text=f"Detecte audio correctamente (nivel {value:.4f}).")
            self._button(self.btn_row, "Continuar", self._step_system_audio, primary=True).pack(side="right")
        else:
            detail = value if not ok else f"nivel muy bajo ({value:.5f})"
            self.title_lbl.config(text="No detecte sonido")
            self.msg_lbl.config(text=(
                f"No logre captar audio del microfono elegido ({detail}). Revisa que "
                "sea el correcto y que no este silenciado, y vuelve a intentar."
            ))
            self._button(self.btn_row, "Saltar por ahora", self._step_system_audio).pack(side="left")
            self._button(self.btn_row, "Elegir/reintentar", self._step_microphone, primary=True).pack(side="right")

    # ---------- Paso 4: Probar audio del sistema (loopback) ----------
    def _step_system_audio(self):
        self._reset_step()
        self.title_lbl.config(text="Probar audio del sistema")
        self.msg_lbl.config(text=(
            "Vamos a reproducir un sonido corto por tus parlantes o audifonos y "
            "confirmar que ScribeMeets lo captura (asi se graba el audio de la "
            "reunion, ademas de tu voz)."
        ))
        self._button(self.btn_row, "Saltar por ahora", self._step_claude_check).pack(side="left")
        self._button(self.btn_row, "Reproducir y probar", self._test_system_audio, primary=True).pack(side="right")

    def _test_system_audio(self):
        self._reset_step()
        self.title_lbl.config(text="Reproduciendo sonido de prueba...")
        self.msg_lbl.config(text="Vas a escuchar un tono corto. No lo silencies.")

        def worker():
            from core import recorder
            try:
                rms = recorder.measure_loopback_rms(seconds=2.0)
                self._events.put(("loopback", (True, rms)))
            except Exception as exc:
                self._events.put(("loopback", (False, str(exc))))

        threading.Thread(target=worker, daemon=True).start()
        self._poll()

    def _loopback_result(self, payload):
        ok, value = payload
        from core import recorder
        self._reset_step()
        if ok and value > recorder.RMS_SILENCE_THRESHOLD:
            self.title_lbl.config(text="Audio del sistema OK")
            self.msg_lbl.config(text=f"Se capturo el sonido correctamente (nivel {value:.4f}).")
            self._button(self.btn_row, "Continuar", self._step_claude_check, primary=True).pack(side="right")
        else:
            detail = value if not ok else f"nivel muy bajo ({value:.5f})"
            self.title_lbl.config(text="No detecte el sonido de prueba")
            self.msg_lbl.config(text=(
                f"No logre capturar el audio del sistema ({detail}). Revisa el volumen "
                "y el dispositivo de reproduccion, y vuelve a intentar."
            ))
            self._button(self.btn_row, "Saltar por ahora", self._step_claude_check).pack(side="left")
            self._button(self.btn_row, "Reintentar", self._step_system_audio, primary=True).pack(side="right")

    # ---------- Paso 5: Deteccion/instalacion de Claude Code ----------
    def _step_claude_check(self):
        self._reset_step()
        self.title_lbl.config(text="Conectar tu Claude Code")
        if _claude_available():
            self._step_session_check()
            return
        if _npm_available():
            self._step_install_claude_auto()
        else:
            self._step_need_npm()

    def _step_need_npm(self):
        self._reset_step()
        self.title_lbl.config(text="Falta Node.js/npm")
        self.msg_lbl.config(text=(
            "ScribeMeets necesita Claude Code, que se instala via npm (viene con "
            "Node.js) y no encontre npm en tu equipo.\n\n"
            "Copia y pega esto en PowerShell:"
        ))
        cmd_box = tk.Entry(self.extra, font=("Consolas", 9), fg=FG, bg=BG_HOVER,
                            relief="flat", insertbackground=FG, readonlybackground=BG_HOVER)
        cmd_box.insert(0, NPM_INSTALL_CMD)
        cmd_box.configure(state="readonly")
        cmd_box.pack(fill="x", ipady=4, pady=(2, 8))
        self._button(self.extra, "Copiar comando", self._copy_npm_cmd).pack(anchor="w")

        self._button(self.btn_row, "Saltar por ahora", self._finish).pack(side="left")
        self._button(self.btn_row, "npm listo", self._step_claude_check, primary=True).pack(side="right")

    def _copy_npm_cmd(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(NPM_INSTALL_CMD)

    def _step_install_claude_auto(self):
        self._reset_step()
        self.title_lbl.config(text="Instalando Claude Code...")
        self.msg_lbl.config(text=(
            "Corriendo 'npm install -g @anthropic-ai/claude-code' por ti. "
            "Puede tardar un minuto, no cierres esta ventana."
        ))

        def worker():
            ok, detail = _install_claude_code()
            self._events.put(("install_claude", (ok, detail)))

        threading.Thread(target=worker, daemon=True).start()
        self._poll()

    def _install_claude_result(self, payload):
        ok, detail = payload
        self._reset_step()
        if ok and _claude_available():
            self._step_session_check()
            return
        self.title_lbl.config(text="No pude instalar Claude Code")
        self.msg_lbl.config(text=(
            f"Detalle: {detail[:250] or 'sin detalle'}\n\n"
            "Tambien lo puedes instalar a mano en una terminal:\n"
            "npm install -g @anthropic-ai/claude-code"
        ))
        self._button(self.btn_row, "Saltar por ahora", self._finish).pack(side="left")
        self._button(self.btn_row, "Reintentar", self._step_claude_check, primary=True).pack(side="right")

    # ---------- Paso 6: Verificacion de sesion ----------
    def _step_session_check(self):
        self._reset_step()
        self.title_lbl.config(text="Verificando tu sesion...")
        self.msg_lbl.config(text="Probando 'claude -p' con tu cuenta. Puede tardar unos segundos.")

        def worker():
            ok = _claude_logged_in()
            self._events.put(("session", ok))

        threading.Thread(target=worker, daemon=True).start()
        self._poll()

    def _session_result(self, ok):
        self._reset_step()
        if ok:
            self._step_transcribe_check()
            return
        self.title_lbl.config(text="Falta iniciar sesion")
        self.msg_lbl.config(text=(
            "Claude Code esta instalado pero no encontre una sesion activa.\n\n"
            "Se abrira una terminal para que inicies sesion con tu cuenta. Cuando "
            "termine, vuelve aqui y presiona Reintentar."
        ))
        self._button(self.btn_row, "Saltar por ahora", self._finish).pack(side="left")
        self._button(self.btn_row, "Reintentar", self._step_session_check).pack(side="right", padx=(0, 8))
        self._button(self.btn_row, "Iniciar sesion", self._launch_login, primary=True).pack(side="right")

    def _launch_login(self):
        subprocess.Popen(["cmd", "/c", "start", "Claude Code - inicia sesion", "cmd", "/k", "claude"])

    # ---------- Paso 7: Prueba de humo del decodificador de audio ----------
    def _step_transcribe_check(self):
        self._reset_step()
        self.title_lbl.config(text="Verificando la transcripcion local...")
        self.msg_lbl.config(text="Un momento...")

        def worker():
            err = _whisper_import_error()
            self._events.put(("transcribe", err))

        threading.Thread(target=worker, daemon=True).start()
        self._poll()

    def _transcribe_result(self, err):
        self._reset_step()
        if err is None:
            self._step_done()
            return
        low = err.lower()
        if any(hint in low for hint in SAC_ERROR_HINTS):
            self.title_lbl.config(text="Windows esta bloqueando la transcripcion")
            self.msg_lbl.config(text=(
                "Smart App Control de Windows esta bloqueando un componente necesario "
                "para transcribir. Para arreglarlo:\n\n"
                "1. Configuracion > Privacidad y seguridad > Seguridad de Windows\n"
                "2. Control de aplicaciones y navegador > Smart App Control\n"
                "3. Cambia de Evaluacion a Apagado\n\n"
                "Vuelve aqui y presiona Reintentar."
            ))
        else:
            self.title_lbl.config(text="No pude verificar la transcripcion")
            self.msg_lbl.config(text=f"Detalle: {err[:200]}")
        self._button(self.btn_row, "Saltar por ahora", self._finish).pack(side="left")
        self._button(self.btn_row, "Reintentar", self._step_transcribe_check, primary=True).pack(side="right")

    # ---------- Paso 8: Listo ----------
    def _step_done(self):
        self._reset_step()
        self.title_lbl.config(text="Todo listo")
        self.msg_lbl.config(text="ScribeMeets esta configurado con tu cuenta. Se abrira la pastilla flotante.")
        self._button(self.btn_row, "Empezar", self._finish, primary=True).pack(side="right")

    def _finish(self):
        mark_onboarded()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def run_if_needed():
    """Muestra el wizard solo si no se ha completado antes. Bloqueante."""
    if already_onboarded():
        return
    Wizard().run()
