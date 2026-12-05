"""Interfaz grafica (Tkinter) con cola de descargas y cancelacion."""

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from config import (
    AUDIO_FORMATS,
    DEFAULT_AUDIO_FORMAT,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_QUALITY,
    VIDEO_QUALITIES,
    has_ffmpeg,
)
from downloader import DownloadCancelled, YouTubeDownloader
from utils import format_duration, format_size, is_url

PLACEHOLDER = "Pega el link del video o playlist..."
BG = "#1e1e2e"
FG = "#cdd6f4"
SUBTLE = "#a6adc8"
ACCENT = "#89b4fa"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("YouTube Downloader")
        self.geometry("700x700")
        self.minsize(660, 640)
        self.configure(bg=BG)
        self.msg_queue = queue.Queue()
        self.downloading = False
        self.cancel_requested = False
        self.current_downloader = None
        self.pending = []
        self._build_ui()
        self._poll_queue()
        if not has_ffmpeg():
            self._log("Aviso: ffmpeg/ffprobe no encontrado. Algunas calidades y el audio pueden fallar.")

    # ------------------------------------------------------------------
    # Construccion de la interfaz
    # ------------------------------------------------------------------

    def _build_ui(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TLabel", background=BG, foreground=FG, font=("Segoe UI", 10))
        style.configure("TButton", font=("Segoe UI", 10, "bold"), padding=6)
        style.configure("TCheckbutton", background=BG, foreground=FG, font=("Segoe UI", 10))
        style.configure("TCombobox", font=("Segoe UI", 10))
        style.configure("Accent.TButton", font=("Segoe UI", 12, "bold"), padding=10)
        style.configure("Horizontal.TProgressbar", troughcolor="#313244", background=ACCENT)

        frame = ttk.Frame(self, padding=16)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text="YouTube Downloader", font=("Segoe UI", 16, "bold"), foreground=ACCENT).pack(pady=(0, 12))

        # URL + agregar a la cola
        url_frame = ttk.Frame(frame)
        url_frame.pack(fill="x", pady=(0, 8))
        self.url_var = tk.StringVar()
        self.url_entry = ttk.Entry(url_frame, textvariable=self.url_var, font=("Segoe UI", 11))
        self.url_entry.pack(side="left", fill="x", expand=True)
        self.url_entry.insert(0, PLACEHOLDER)
        self.url_entry.bind("<FocusIn>", lambda e: self._clear_placeholder())
        self.url_entry.bind("<FocusOut>", lambda e: self._add_placeholder())
        self.url_entry.bind("<Return>", lambda e: self._add_url())
        self.add_btn = ttk.Button(url_frame, text="Anadir", command=self._add_url)
        self.add_btn.pack(side="left", padx=(6, 0))

        # Cola
        queue_header = ttk.Frame(frame)
        queue_header.pack(fill="x")
        ttk.Label(queue_header, text="Cola de descargas:").pack(side="left")
        ttk.Button(queue_header, text="Quitar", command=self._remove_selected).pack(side="right")
        ttk.Button(queue_header, text="Limpiar", command=self._clear_queue).pack(side="right", padx=(0, 6))

        queue_frame = ttk.Frame(frame)
        queue_frame.pack(fill="x", pady=(2, 8))
        self.queue_box = tk.Listbox(
            queue_frame, height=4, bg="#181825", fg=FG, font=("Consolas", 9),
            selectbackground="#45475a", relief="flat", bd=0, highlightthickness=0,
        )
        self.queue_box.pack(side="left", fill="both", expand=True)
        queue_scroll = ttk.Scrollbar(queue_frame, orient="vertical", command=self.queue_box.yview)
        queue_scroll.pack(side="right", fill="y")
        self.queue_box.configure(yscrollcommand=queue_scroll.set)

        # Opciones
        opts = ttk.Frame(frame)
        opts.pack(fill="x", pady=(0, 8))

        ttk.Label(opts, text="Calidad:").grid(row=0, column=0, sticky="w")
        self.quality_var = tk.StringVar(value=DEFAULT_QUALITY)
        ttk.Combobox(opts, textvariable=self.quality_var, values=VIDEO_QUALITIES,
                     state="readonly", width=10).grid(row=0, column=1, padx=(4, 16))

        self.audio_var = tk.BooleanVar()
        ttk.Checkbutton(opts, text="Solo audio", variable=self.audio_var).grid(row=0, column=2, sticky="w")

        self.audio_format_var = tk.StringVar(value=DEFAULT_AUDIO_FORMAT)
        self.audio_combo = ttk.Combobox(opts, textvariable=self.audio_format_var,
                                       values=list(AUDIO_FORMATS), state="disabled", width=6)
        self.audio_combo.grid(row=0, column=3, padx=(4, 16))
        self.audio_var.trace_add("write", lambda *_: self._sync_audio_state())

        self.playlist_var = tk.BooleanVar()
        ttk.Checkbutton(opts, text="Playlist", variable=self.playlist_var).grid(row=0, column=4, sticky="w")

        # Selector de formato exacto
        fmt_frame = ttk.Frame(frame)
        fmt_frame.pack(fill="x", pady=(0, 8))
        ttk.Label(fmt_frame, text="Formato:").pack(side="left")
        self.format_var = tk.StringVar(value="auto")
        self.format_combo = ttk.Combobox(fmt_frame, textvariable=self.format_var, values=["auto"],
                                        state="readonly", width=12)
        self.format_combo.pack(side="left", padx=(4, 8))
        self.formats_btn = ttk.Button(fmt_frame, text="Ver formatos", command=self._show_formats)
        self.formats_btn.pack(side="left")

        # Carpeta de destino
        out_frame = ttk.Frame(frame)
        out_frame.pack(fill="x", pady=(0, 8))
        ttk.Label(out_frame, text="Guardar en:").pack(side="left")
        self.output_var = tk.StringVar(value=str(DEFAULT_OUTPUT_DIR))
        ttk.Entry(out_frame, textvariable=self.output_var, font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, padx=(5, 5))
        ttk.Button(out_frame, text="Examinar", command=self._browse).pack(side="right")

        # Acciones
        actions = ttk.Frame(frame)
        actions.pack(fill="x", pady=(4, 8))
        self.dl_btn = ttk.Button(actions, text="DESCARGAR COLA", style="Accent.TButton", command=self._start_download)
        self.dl_btn.pack(side="left", fill="x", expand=True)
        self.cancel_btn = ttk.Button(actions, text="CANCELAR", command=self._cancel_download, state="disabled")
        self.cancel_btn.pack(side="left", padx=(8, 0))

        # Progreso
        self.progress_var = tk.DoubleVar()
        ttk.Progressbar(frame, variable=self.progress_var, maximum=100).pack(fill="x", pady=(0, 4))

        self.status_var = tk.StringVar(value="Listo")
        ttk.Label(frame, textvariable=self.status_var, font=("Segoe UI", 9), foreground=SUBTLE).pack(anchor="w")

        # Log
        log_frame = ttk.Frame(frame)
        log_frame.pack(fill="both", expand=True, pady=(8, 0))
        self.log_text = tk.Text(
            log_frame, height=8, bg="#181825", fg=FG, font=("Consolas", 9),
            state="disabled", wrap="word", relief="flat", bd=0, highlightthickness=0,
        )
        self.log_text.pack(side="left", fill="both", expand=True)
        log_scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        log_scroll.pack(side="right", fill="y")
        self.log_text.configure(yscrollcommand=log_scroll.set)

    # ------------------------------------------------------------------
    # Acciones simples
    # ------------------------------------------------------------------

    def _clear_placeholder(self):
        if self.url_entry.get() == PLACEHOLDER:
            self.url_entry.delete(0, "end")

    def _add_placeholder(self):
        if not self.url_entry.get():
            self.url_entry.insert(0, PLACEHOLDER)

    def _add_url(self):
        url = self.url_var.get().strip()
        if not url or url == PLACEHOLDER:
            messagebox.showwarning("Aviso", "Pega un link primero")
            return
        if not is_url(url):
            messagebox.showerror("Error", "El link no es una URL valida")
            return
        self.queue_box.insert("end", url)
        self.url_var.set("")
        self.url_entry.focus_set()

    def _remove_selected(self):
        for index in reversed(self.queue_box.curselection()):
            self.queue_box.delete(index)

    def _clear_queue(self):
        self.queue_box.delete(0, "end")

    def _browse(self):
        folder = filedialog.askdirectory(initialdir=self.output_var.get())
        if folder:
            self.output_var.set(folder)

    def _sync_audio_state(self):
        self.audio_combo.configure(state="readonly" if self.audio_var.get() else "disabled")

    def _show_formats(self):
        url = self.url_var.get().strip()
        if not is_url(url):
            items = list(self.queue_box.get(0, "end"))
            url = items[0] if items else ""
        if not is_url(url):
            messagebox.showwarning("Aviso", "Pega un link valido o agrega uno a la cola")
            return
        self.formats_btn.configure(state="disabled")
        self.status_var.set("Obteniendo formatos...")
        threading.Thread(target=self._formats_worker, args=(url,), daemon=True).start()

    def _formats_worker(self, url):
        dl = YouTubeDownloader()
        formats = dl.get_formats(url)
        if formats:
            self.msg_queue.put(("formats", formats))
        else:
            self.msg_queue.put(("formats_error", dl.last_error or "No se encontraron formatos"))

    def _open_formats_dialog(self, formats):
        win = tk.Toplevel(self)
        win.title("Formatos disponibles")
        win.geometry("780x440")
        win.configure(bg=BG)
        win.transient(self)

        columns = ("id", "ext", "res", "fps", "size", "vcodec", "acodec", "note")
        headings = {
            "id": "ID", "ext": "Ext", "res": "Resolucion", "fps": "FPS",
            "size": "Tamano", "vcodec": "Video", "acodec": "Audio", "note": "Nota",
        }
        widths = {"id": 70, "ext": 50, "res": 90, "fps": 45, "size": 80,
                  "vcodec": 110, "acodec": 90, "note": 150}
        tree = ttk.Treeview(win, columns=columns, show="headings", height=15)
        for col in columns:
            tree.heading(col, text=headings[col])
            tree.column(col, width=widths[col], anchor="w")
        for f in formats:
            tree.insert("", "end", values=(
                f["id"], f["ext"], f["resolution"], f["fps"] or "",
                format_size(f["filesize"]), f["vcodec"] or "-", f["acodec"] or "-", f["note"],
            ))
        tree.pack(fill="both", expand=True, padx=10, pady=10)

        def use_selected(event=None):
            selection = tree.selection()
            if not selection:
                return
            values = tree.item(selection[0], "values")
            self.format_combo.configure(values=["auto"] + [str(f["id"]) for f in formats])
            self.format_var.set(str(values[0]))
            win.destroy()

        tree.bind("<Double-1>", use_selected)
        ttk.Button(win, text="Usar formato seleccionado", command=use_selected).pack(pady=(0, 10))

    def _log(self, msg):
        self.log_text.configure(state="normal")
        self.log_text.insert("end", msg + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    # ------------------------------------------------------------------
    # Cola de mensajes desde el hilo de descarga
    # ------------------------------------------------------------------

    def _poll_queue(self):
        try:
            while True:
                kind, data = self.msg_queue.get_nowait()
                if kind == "log":
                    self._log(data)
                elif kind == "status":
                    self.status_var.set(data)
                elif kind == "progress":
                    self.progress_var.set(data)
                elif kind == "formats":
                    self.formats_btn.configure(state="normal")
                    self.status_var.set("Listo")
                    self._open_formats_dialog(data)
                elif kind == "formats_error":
                    self.formats_btn.configure(state="normal")
                    self.status_var.set("Listo")
                    messagebox.showerror("Error", data)
                elif kind == "done":
                    self._on_done(data)
        except queue.Empty:
            pass
        self.after(100, self._poll_queue)

    def _on_done(self, remaining):
        for url in remaining or []:
            self.queue_box.insert("end", url)
        self.downloading = False
        self.cancel_requested = False
        self.current_downloader = None
        self.dl_btn.configure(state="normal")
        self.add_btn.configure(state="normal")
        self.cancel_btn.configure(state="disabled")
        self.progress_var.set(0)
        self.status_var.set("Cancelado" if remaining else "Listo")

    # ------------------------------------------------------------------
    # Descarga
    # ------------------------------------------------------------------

    def _start_download(self):
        if self.downloading:
            return
        items = list(self.queue_box.get(0, "end"))
        if not items:
            messagebox.showwarning("Aviso", "La cola esta vacia")
            return
        if not self.output_var.get().strip():
            messagebox.showerror("Error", "Elige una carpeta de destino")
            return

        self.pending = items
        self.queue_box.delete(0, "end")
        self.cancel_requested = False
        self.downloading = True
        self.dl_btn.configure(state="disabled")
        self.add_btn.configure(state="disabled")
        self.cancel_btn.configure(state="normal")
        self.progress_var.set(0)
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

        options = {
            "output": Path(self.output_var.get()),
            "quality": self.quality_var.get(),
            "audio_only": self.audio_var.get(),
            "audio_format": self.audio_format_var.get(),
            "playlist": self.playlist_var.get(),
            "format_id": None if self.format_var.get() == "auto" else self.format_var.get(),
        }
        threading.Thread(target=self._worker, args=(options,), daemon=True).start()

    def _cancel_download(self):
        if not self.downloading:
            return
        self.cancel_requested = True
        self.status_var.set("Cancelando...")
        self.cancel_btn.configure(state="disabled")
        if self.current_downloader:
            self.current_downloader.cancel()

    def _worker(self, options):
        q = self.msg_queue
        pending = list(self.pending)

        def hook(d):
            if d.get("status") == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                done = d.get("downloaded_bytes") or 0
                if total:
                    pct = done / total * 100
                    speed = d.get("speed")
                    eta = d.get("eta")
                    extra = f" @ {format_size(speed)}/s" if speed else ""
                    extra += f" ETA {format_duration(eta)}" if eta else ""
                    q.put(("progress", pct))
                    q.put(("status", f"Descargando... {pct:.1f}%{extra}"))
            elif d.get("status") == "finished":
                q.put(("status", "Procesando..."))
                q.put(("progress", 100))

        total_items = len(pending)
        while pending and not self.cancel_requested:
            url = pending[0]
            q.put(("log", f"[{total_items - len(pending) + 1}/{total_items}] {url}"))
            dl = YouTubeDownloader(
                output_dir=options["output"],
                quality=options["quality"],
                progress_hook=hook,
                playlist=options["playlist"],
                format_id=options["format_id"],
            )
            self.current_downloader = dl
            try:
                results = dl.download(url, audio_only=options["audio_only"], audio_format=options["audio_format"])
            except DownloadCancelled:
                q.put(("log", "[CANCELADO] Descarga cancelada"))
                break
            finally:
                self.current_downloader = None
            pending.pop(0)

            if not results:
                q.put(("log", f"[ERROR] {dl.last_error or 'No se descargo nada'}"))
            for item in results:
                if item.get("error"):
                    q.put(("log", f"[ERROR] {item.get('title')}: {item['error']}"))
                else:
                    q.put(("log", f"[OK] {item.get('title')}"))
                    q.put(("log", f"     {item.get('filepath')}"))
            q.put(("progress", 0))

        q.put(("done", pending))


def run():
    app = App()
    app.mainloop()
