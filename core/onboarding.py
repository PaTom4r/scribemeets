"""Onboarding: wizard de primera vez que conecta la suscripcion de Claude Code
del usuario y detecta problemas conocidos (Claude Code ausente/sin sesion, Smart
App Control bloqueando faster-whisper) antes de abrir la pastilla flotante.
"""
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


def already_onboarded():
    return MARKER.exists()


def mark_onboarded():
    MARKER.parent.mkdir(parents=True, exist_ok=True)
    MARKER.write_text("ok", encoding="utf-8")


def _claude_available():
    return any(shutil.which(n) for n in ("claude", "claude.cmd", "claude.exe"))


def _claude_logged_in():
    cmd = ["cmd", "/c", "claude", "-p", "responde solo con OK"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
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
        self.root.geometry("440x280")
        self.root.attributes("-topmost", True)
        self._events = queue.Queue()

        self.body = tk.Frame(self.root, bg=BG, padx=20, pady=16)
        self.body.pack(fill="both", expand=True)

        self.title_lbl = tk.Label(self.body, text="", fg=FG, bg=BG,
                                   font=("Segoe UI", 12, "bold"), justify="left", anchor="w")
        self.title_lbl.pack(fill="x")

        self.msg_lbl = tk.Label(self.body, text="", fg=FG, bg=BG, font=("Segoe UI", 9),
                                 justify="left", anchor="w", wraplength=400)
        self.msg_lbl.pack(fill="x", pady=(8, 12))

        self.btn_row = tk.Frame(self.body, bg=BG)
        self.btn_row.pack(fill="x", side="bottom")

        self._step_welcome()

    # ---------- Helpers de UI ----------
    def _button(self, parent, text, command, primary=False):
        btn = tk.Button(parent, text=text, command=command,
                         bg=ACCENT if primary else BG_HOVER, fg="white" if primary else FG,
                         relief="flat", bd=0, activebackground="#3a3a3a",
                         font=("Segoe UI", 9), padx=10, pady=4, cursor="hand2")
        return btn

    def _clear_buttons(self):
        for w in self.btn_row.winfo_children():
            w.destroy()

    def _poll(self):
        try:
            kind, payload = self._events.get_nowait()
        except queue.Empty:
            self.root.after(150, self._poll)
            return
        if kind == "session":
            self._session_result(payload)
        elif kind == "audio":
            self._audio_result(payload)

    # ---------- Paso 1: Bienvenida ----------
    def _step_welcome(self):
        self.title_lbl.config(text="Bienvenido a ScribeMeets")
        self.msg_lbl.config(text=(
            "Graba reuniones (sistema + microfono), las transcribe localmente y las "
            "resume con Claude.\n\nPrivado por diseno: el audio nunca sale de tu PC. "
            "Solo el texto transcrito viaja a Anthropic para generar el resumen."
        ))
        self._clear_buttons()
        self._button(self.btn_row, "Continuar", self._step_folder, primary=True).pack(side="right")

    # ---------- Paso 2: Carpeta de guardado ----------
    def _step_folder(self):
        self.title_lbl.config(text="Carpeta de guardado")
        self._folder_choice = settings.load().get("output_dir") or str(Path.home() / "ScribeMeets")
        self._render_folder_msg()
        self._clear_buttons()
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
        self._step_claude_check()

    # ---------- Paso 3: Deteccion de Claude Code ----------
    def _step_claude_check(self):
        self.title_lbl.config(text="Conectar tu Claude Code")
        if _claude_available():
            self._step_session_check()
            return
        self.msg_lbl.config(text=(
            "No encontre Claude Code instalado. ScribeMeets usa tu suscripcion mensual "
            "(sin cobro por token) via el comando 'claude -p'.\n\n"
            "Instalalo abriendo una terminal y corriendo:\n"
            "npm install -g @anthropic-ai/claude-code\n\n"
            "(Necesitas Node.js instalado primero: nodejs.org)"
        ))
        self._clear_buttons()
        self._button(self.btn_row, "Saltar por ahora", self._finish).pack(side="left")
        self._button(self.btn_row, "Ya lo instale, verificar", self._step_claude_check,
                      primary=True).pack(side="right")

    # ---------- Paso 4: Verificacion de sesion ----------
    def _step_session_check(self):
        self.title_lbl.config(text="Verificando tu sesion...")
        self.msg_lbl.config(text="Probando 'claude -p' con tu cuenta. Puede tardar unos segundos.")
        self._clear_buttons()

        def worker():
            ok = _claude_logged_in()
            self._events.put(("session", ok))

        threading.Thread(target=worker, daemon=True).start()
        self._poll()

    def _session_result(self, ok):
        if ok:
            self._step_audio_check()
            return
        self.title_lbl.config(text="Falta iniciar sesion")
        self.msg_lbl.config(text=(
            "Claude Code esta instalado pero no encontre una sesion activa.\n\n"
            "Se abrira una terminal para que inicies sesion con tu cuenta. Cuando "
            "termine, vuelve aqui y presiona Reintentar."
        ))
        self._clear_buttons()
        self._button(self.btn_row, "Saltar por ahora", self._finish).pack(side="left")
        self._button(self.btn_row, "Reintentar", self._step_session_check).pack(side="right", padx=(0, 8))
        self._button(self.btn_row, "Iniciar sesion", self._launch_login, primary=True).pack(side="right")

    def _launch_login(self):
        subprocess.Popen(["cmd", "/c", "start", "Claude Code - inicia sesion", "cmd", "/k", "claude"])

    # ---------- Paso 5: Prueba de humo del decodificador de audio ----------
    def _step_audio_check(self):
        self.title_lbl.config(text="Verificando la transcripcion local...")
        self.msg_lbl.config(text="Un momento...")
        self._clear_buttons()

        def worker():
            err = _whisper_import_error()
            self._events.put(("audio", err))

        threading.Thread(target=worker, daemon=True).start()
        self._poll()

    def _audio_result(self, err):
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
        self._clear_buttons()
        self._button(self.btn_row, "Saltar por ahora", self._finish).pack(side="left")
        self._button(self.btn_row, "Reintentar", self._step_audio_check, primary=True).pack(side="right")

    # ---------- Paso 6: Listo ----------
    def _step_done(self):
        self.title_lbl.config(text="Todo listo")
        self.msg_lbl.config(text="ScribeMeets esta configurado con tu cuenta. Se abrira la pastilla flotante.")
        self._clear_buttons()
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
