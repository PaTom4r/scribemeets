"""Widget flotante: pastilla arrastrable que orquesta record -> transcribe -> resumen.

Sin dependencias nuevas (solo tkinter, stdlib). Minimizable a una pastilla pequena
que sigue siendo arrastrable; boton derecho para cambiar el titulo o salir.
"""
import os
import queue
import threading
import tkinter as tk
from tkinter import messagebox, simpledialog

import config
from core import naming, recorder, settings, summarizer, transcriber

BG = "#1e1e1e"
BG_HOVER = "#2b2b2b"
FG = "#e6e6e6"
COLOR = {
    "idle": "#4a90d9",
    "recording": "#e5484d",
    "transcribing": "#f5a623",
    "summarizing": "#f5a623",
    "done": "#2ecc71",
}
LABEL = {
    "idle": "Idle",
    "recording": "Grabando...",
    "transcribing": "Transcribiendo...",
    "summarizing": "Resumiendo...",
    "done": "Listo",
}
ACTION_LABEL = {
    "idle": "Grabar",
    "recording": "Detener",
    "done": "Abrir resumen",
}


class Widget:
    def __init__(self):
        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=BG)
        self.root.geometry("+80+80")
        try:
            self.root.wm_attributes("-toolwindow", True)
        except tk.TclError:
            pass

        self.state = "idle"
        self.minimized = False
        self.title = "reunion"
        self.stop_event = None
        self.wav_path = None
        self.summary_path = None
        self.events = queue.Queue()

        self._build_ui()
        self._bind_drag()
        self._bind_context_menu()
        self._render()
        self.root.after(150, self._poll)

    # ---------- UI ----------
    def _build_ui(self):
        self.frame = tk.Frame(self.root, bg=BG, padx=10, pady=6)
        self.frame.pack()

        self.dot = tk.Label(self.frame, text="●", fg=COLOR["idle"], bg=BG,
                            font=("Segoe UI", 12))
        self.dot.grid(row=0, column=0, padx=(0, 6))

        self.status_lbl = tk.Label(self.frame, text=LABEL["idle"], fg=FG, bg=BG,
                                    font=("Segoe UI", 9))
        self.status_lbl.grid(row=0, column=1, sticky="w")

        self.action_btn = tk.Button(
            self.frame, text=ACTION_LABEL["idle"], command=self._on_action,
            bg=BG_HOVER, fg=FG, relief="flat", bd=0, activebackground="#3a3a3a",
            activeforeground=FG, font=("Segoe UI", 9), padx=8, cursor="hand2",
        )
        self.action_btn.grid(row=0, column=2, padx=(8, 4))

        self.min_btn = tk.Button(
            self.frame, text="—", command=self.toggle_minimize,
            bg=BG, fg=FG, relief="flat", bd=0, activebackground="#3a3a3a",
            activeforeground=FG, font=("Segoe UI", 9), width=2, cursor="hand2",
        )
        self.min_btn.grid(row=0, column=3)

        self.close_btn = tk.Button(
            self.frame, text="✕", command=self._on_close,
            bg=BG, fg=FG, relief="flat", bd=0, activebackground="#c0392b",
            activeforeground="white", font=("Segoe UI", 9), width=2, cursor="hand2",
        )
        self.close_btn.grid(row=0, column=4, padx=(2, 0))

    def _bind_drag(self):
        for w in (self.root, self.frame, self.dot, self.status_lbl):
            w.bind("<ButtonPress-1>", self._drag_start)
            w.bind("<B1-Motion>", self._drag_move)

    def _bind_context_menu(self):
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="Titulo...", command=self._ask_title)
        menu.add_command(label="Microfono...", command=self._choose_microphone)
        menu.add_separator()
        menu.add_command(label="Salir", command=self._on_close)
        for w in (self.dot, self.status_lbl, self.frame):
            w.bind("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))

    def _drag_start(self, event):
        self._drag_x = event.x_root - self.root.winfo_x()
        self._drag_y = event.y_root - self.root.winfo_y()

    def _drag_move(self, event):
        self.root.geometry(f"+{event.x_root - self._drag_x}+{event.y_root - self._drag_y}")

    def _ask_title(self):
        if self.state != "idle":
            return
        new = simpledialog.askstring("Titulo de la reunion", "Titulo:",
                                     initialvalue=self.title, parent=self.root)
        if new:
            self.title = new

    def _choose_microphone(self):
        if self.state != "idle":
            return
        default_label = "(predeterminado del sistema)"
        try:
            device_names = recorder.list_microphone_names()
        except Exception as exc:
            messagebox.showerror("Microfono", f"No pude listar microfonos: {exc}", parent=self.root)
            return

        current = settings.load().get("microphone")
        win = tk.Toplevel(self.root, bg=BG)
        win.title("Elegir microfono")
        win.attributes("-topmost", True)
        win.resizable(False, False)

        tk.Label(win, text="Microfono de entrada:", fg=FG, bg=BG,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=14, pady=(12, 6))

        var = tk.StringVar(value=current or default_label)
        options_frame = tk.Frame(win, bg=BG)
        options_frame.pack(padx=14, pady=(0, 10), fill="both")
        for opt in [default_label] + device_names:
            tk.Radiobutton(
                options_frame, text=opt, variable=var, value=opt, fg=FG, bg=BG,
                selectcolor=BG_HOVER, activebackground=BG, activeforeground=FG,
                font=("Segoe UI", 9), anchor="w", justify="left",
            ).pack(fill="x", anchor="w")

        def _save():
            chosen = var.get()
            settings.save({"microphone": None if chosen == default_label else chosen})
            win.destroy()

        btn_row = tk.Frame(win, bg=BG)
        btn_row.pack(fill="x", padx=14, pady=(0, 12))
        self._button(btn_row, "Cancelar", win.destroy).pack(side="right", padx=(0, 8))
        self._button(btn_row, "Guardar", _save, primary=True).pack(side="right")

    def _button(self, parent, text, command, primary=False):
        return tk.Button(
            parent, text=text, command=command,
            bg="#4a90d9" if primary else BG_HOVER, fg="white" if primary else FG,
            relief="flat", bd=0, activebackground="#3a3a3a", activeforeground=FG,
            font=("Segoe UI", 9), padx=10, pady=4, cursor="hand2",
        )

    def _on_close(self):
        if self.state not in ("idle", "done"):
            if not messagebox.askyesno(
                "Cerrar ScribeMeets",
                "Hay una grabacion/proceso en curso. Si cierras ahora se pierde. Cerrar igual?",
                parent=self.root,
            ):
                return
        self.root.destroy()

    # ---------- Render ----------
    def _render(self):
        self.dot.config(fg=COLOR[self.state])
        if self.minimized:
            self.status_lbl.grid_remove()
            self.action_btn.grid_remove()
            self.min_btn.config(text="▢")
        else:
            self.status_lbl.grid()
            self.min_btn.config(text="—")
            self.status_lbl.config(text=LABEL[self.state])
            if self.state in ACTION_LABEL:
                self.action_btn.config(text=ACTION_LABEL[self.state], state="normal")
                self.action_btn.grid()
            else:
                self.action_btn.grid_remove()
        self.root.update_idletasks()

    def toggle_minimize(self):
        self.minimized = not self.minimized
        self._render()

    # ---------- Acciones (main thread) ----------
    def _on_action(self):
        if self.state == "idle":
            self._start_recording()
        elif self.state == "recording":
            self._stop_recording()
        elif self.state == "done":
            self._open_summary_and_reset()

    def _start_recording(self):
        self.stop_event = threading.Event()
        self.wav_path = naming.next_versioned_path(config.RECORDINGS_DIR, self.title, "wav")
        self.state = "recording"
        self._render()

        def worker():
            try:
                recorder.record(self.wav_path, stop_event=self.stop_event)
                self.events.put(("recorded", None))
            except Exception as exc:
                self.events.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _stop_recording(self):
        self.action_btn.config(state="disabled")
        self.stop_event.set()

    def _run_transcription(self):
        self.state = "transcribing"
        self._render()

        def worker():
            try:
                result = transcriber.transcribe(self.wav_path)
                md = transcriber.to_markdown(result, self.title)
                out = naming.next_versioned_path(config.OUTPUT_DIR,
                                                 f"{self.title}_transcripcion", "md")
                out.write_text(md, encoding="utf-8")
                self.events.put(("transcribed", result["text"]))
            except Exception as exc:
                self.events.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _run_summary(self, transcript_text):
        self.state = "summarizing"
        self._render()

        def worker():
            try:
                summary = summarizer.summarize(transcript_text, title=self.title)
                md = summarizer.to_markdown(summary, self.title)
                out = naming.next_versioned_path(config.OUTPUT_DIR,
                                                 f"{self.title}_resumen", "md")
                out.write_text(md, encoding="utf-8")
                self.events.put(("done", str(out)))
            except Exception as exc:
                self.events.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _open_summary_and_reset(self):
        if self.summary_path:
            os.startfile(self.summary_path)  # noqa: S606 (uso local, ruta propia)
        self.state = "idle"
        self._render()

    # ---------- Loop de eventos (thread-safe: solo el hilo principal toca la UI) ----------
    def _poll(self):
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == "recorded":
                    self._run_transcription()
                elif kind == "transcribed":
                    self._run_summary(payload)
                elif kind == "done":
                    self.summary_path = payload
                    self.state = "done"
                    self._render()
                elif kind == "error":
                    self.status_lbl.config(text=f"Error: {payload[:35]}")
                    self.state = "idle"
                    self.action_btn.config(text=ACTION_LABEL["idle"], state="normal")
                    # _render() lo oculta en transcribing/summarizing; sin esto
                    # el boton no vuelve y el widget queda inutilizable.
                    self.action_btn.grid()
                    self.dot.config(fg=COLOR["idle"])
        except queue.Empty:
            pass
        self.root.after(150, self._poll)

    def run(self):
        self.root.mainloop()


def main():
    from core import onboarding
    onboarding.run_if_needed()
    Widget().run()


if __name__ == "__main__":
    main()
