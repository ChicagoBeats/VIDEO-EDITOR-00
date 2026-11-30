"""BeatForge Studio: simple desktop UI (Tkinter ships with Python, works on Windows 7/8)."""
import glob
import json
import os
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from PIL import ImageTk

from .audio import BANDS
from .paths import app_dir
from .reactor import Reactor
from . import render as R

MEDIA = [("Video or image", "*.mp4 *.mov *.mkv *.avi *.webm *.wmv *.m4v *.png *.jpg *.jpeg *.bmp"), ("All", "*.*")]
AUDIO = [("Audio or video", "*.mp3 *.wav *.flac *.m4a *.aac *.ogg *.mp4 *.mov *.mkv"), ("All", "*.*")]


def load_json_folder(name):
    out = {}
    for p in sorted(glob.glob(os.path.join(app_dir(), name, "*.json"))):
        try:
            with open(p) as f:
                data = json.load(f)
            out[data.get("name", os.path.basename(p))] = (p, data)
        except Exception:
            pass
    return out


class App(tk.Tk):
    def __init__(self):
        tk.Tk.__init__(self)
        self.title("BeatForge Studio")
        self.geometry("760x720")
        self.media = tk.StringVar()
        self.audio = tk.StringVar()
        self.preset = tk.StringVar()
        self.effect = tk.StringVar(value="(use preset)")
        self.band = tk.StringVar(value="bass")
        self.vars = {"attack_ms": tk.DoubleVar(value=30), "release_ms": tk.DoubleVar(value=180),
                     "sensitivity": tk.DoubleVar(value=1.0), "threshold": tk.DoubleVar(value=0.0)}
        self.start = tk.StringVar(value="0")
        self.end = tk.StringVar(value="")
        self.fps = tk.StringVar(value="30")
        self.q = queue.Queue()
        self.cancel_flag = False
        self.curve = None
        self.presets = load_json_folder("presets")
        self.effects = load_json_folder("effects")
        self.reactor = Reactor()
        self._build()
        self._poll()
        if self.presets:
            self.preset.set(sorted(self.presets)[0])
            self.on_preset()

    # ---------- layout ----------
    def _build(self):
        pad = {"padx": 8, "pady": 3}
        f = ttk.Frame(self)
        f.pack(fill="x", **pad)
        for r, (label, var, filt) in enumerate([("Video / image", self.media, MEDIA),
                                                ("Audio (optional for video)", self.audio, AUDIO)]):
            ttk.Label(f, text=label, width=24).grid(row=r, column=0, sticky="w")
            ttk.Entry(f, textvariable=var).grid(row=r, column=1, sticky="ew")
            ttk.Button(f, text="Browse", command=lambda v=var, ft=filt: self.browse(v, ft)).grid(row=r, column=2)
        f.columnconfigure(1, weight=1)

        g = ttk.LabelFrame(self, text="Reactor (saved as a preset)")
        g.pack(fill="x", **pad)
        ttk.Label(g, text="Preset").grid(row=0, column=0, sticky="w")
        cb = ttk.Combobox(g, textvariable=self.preset, values=sorted(self.presets), state="readonly", width=24)
        cb.grid(row=0, column=1, sticky="w")
        cb.bind("<<ComboboxSelected>>", lambda e: self.on_preset())
        ttk.Button(g, text="Randomize", command=self.randomize).grid(row=0, column=2, padx=4)
        ttk.Button(g, text="Save preset", command=self.save_preset).grid(row=0, column=3)
        ttk.Label(g, text="Effect").grid(row=1, column=0, sticky="w")
        ttk.Combobox(g, textvariable=self.effect, values=["(use preset)"] + sorted(self.effects),
                     state="readonly", width=24).grid(row=1, column=1, sticky="w")
        ttk.Label(g, text="Reacts to").grid(row=2, column=0, sticky="w")
        ttk.Combobox(g, textvariable=self.band, values=list(BANDS), state="readonly", width=24).grid(row=2, column=1, sticky="w")
        rng = {"attack_ms": (5, 150), "release_ms": (40, 600), "sensitivity": (0.3, 2.0), "threshold": (0.0, 0.8)}
        for i, (k, v) in enumerate(self.vars.items()):
            ttk.Label(g, text=k.replace("_", " ").title()).grid(row=3 + i, column=0, sticky="w")
            ttk.Scale(g, variable=v, from_=rng[k][0], to=rng[k][1], length=300).grid(row=3 + i, column=1, columnspan=2, sticky="w")
            ttk.Label(g, textvariable=v, width=6).grid(row=3 + i, column=3)

        h = ttk.LabelFrame(self, text="Highlight range (seconds). Effect only reacts inside it; blank end = to the end")
        h.pack(fill="x", **pad)
        ttk.Label(h, text="Start").pack(side="left")
        ttk.Entry(h, textvariable=self.start, width=8).pack(side="left", padx=4)
        ttk.Label(h, text="End").pack(side="left")
        ttk.Entry(h, textvariable=self.end, width=8).pack(side="left", padx=4)
        ttk.Label(h, text="FPS").pack(side="left", padx=(12, 0))
        ttk.Entry(h, textvariable=self.fps, width=5).pack(side="left", padx=4)

        b = ttk.Frame(self)
        b.pack(fill="x", **pad)
        ttk.Button(b, text="1. Analyze audio", command=self.analyze).pack(side="left")
        ttk.Button(b, text="2. Preview peak", command=self.preview).pack(side="left", padx=6)
        ttk.Button(b, text="3. Export MP4", command=self.export).pack(side="left")
        ttk.Button(b, text="Cancel", command=lambda: setattr(self, "cancel_flag", True)).pack(side="left", padx=6)

        self.canvas = tk.Canvas(self, height=110, bg="#111")
        self.canvas.pack(fill="x", **pad)
        self.prev = ttk.Label(self)
        self.prev.pack(pady=4)
        self.bar = ttk.Progressbar(self, maximum=1.0)
        self.bar.pack(fill="x", **pad)
        self.status = ttk.Label(self, text="Pick a video or image, then Analyze.")
        self.status.pack(anchor="w", padx=8)

    # ---------- helpers ----------
    def browse(self, var, filt):
        p = filedialog.askopenfilename(filetypes=filt)
        if p:
            var.set(p)
            self.curve = None

    def on_preset(self):
        name = self.preset.get()
        if name in self.presets:
            self.reactor = Reactor(**self.presets[name][1])
            self.band.set(self.reactor.band)
            for k, v in self.vars.items():
                v.set(round(getattr(self.reactor, k), 2))
            self.curve = None

    def current(self):
        r = Reactor(**self.reactor.__dict__)
        r.band = self.band.get()
        for k, v in self.vars.items():
            setattr(r, k, round(float(v.get()), 2))
        if self.effect.get() in self.effects:
            m = self.effects[self.effect.get()][1]
            r.effects = [{"effect": m["effect"], "params": m.get("params", {})}]
        return r

    def randomize(self):
        r = self.current().randomized()
        self.band.set(r.band)
        for k, v in self.vars.items():
            v.set(round(getattr(r, k), 2))
        self.curve = None
        self.status.config(text="Randomized. Analyze again to see the new reaction.")

    def save_preset(self):
        p = filedialog.asksaveasfilename(initialdir=os.path.join(app_dir(), "presets"),
                                         defaultextension=".json", filetypes=[("Preset", "*.json")])
        if p:
            r = self.current()
            r.name = os.path.splitext(os.path.basename(p))[0]
            r.save(p)
            self.presets = load_json_folder("presets")
            self.status.config(text="Saved preset " + r.name)

    def times(self):
        s = float(self.start.get() or 0)
        e = float(self.end.get()) if self.end.get().strip() else None
        return s, e

    def audio_src(self):
        a = self.audio.get() or (self.media.get() if R.is_video(self.media.get()) else "")
        if not a:
            raise ValueError("Pick an audio file.")
        return a

    def run_bg(self, fn, done):
        def work():
            try:
                self.q.put(("done", done, fn()))
            except R.Cancelled:
                self.q.put(("msg", "Cancelled."))
            except Exception as ex:
                self.q.put(("err", str(ex)))
        threading.Thread(target=work, daemon=True).start()

    def _poll(self):
        try:
            while True:
                m = self.q.get_nowait()
                if m[0] == "done":
                    m[1](m[2])
                elif m[0] == "prog":
                    self.bar["value"] = m[1]
                elif m[0] == "msg":
                    self.status.config(text=m[1])
                elif m[0] == "err":
                    self.status.config(text="Error")
                    messagebox.showerror("BeatForge", m[1] + "\n\nIs ffmpeg.exe next to the app or on PATH?")
        except queue.Empty:
            pass
        self.after(100, self._poll)

    # ---------- actions ----------
    def analyze(self):
        try:
            media, aud, fps, r = self.media.get(), self.audio_src(), int(self.fps.get()), self.current()
        except Exception as ex:
            return messagebox.showerror("BeatForge", str(ex))
        self.status.config(text="Analyzing audio...")
        self.run_bg(lambda: R.reaction_for(r, aud, fps), self.show_curve)

    def show_curve(self, curve):
        self.curve = curve
        c = self.canvas
        c.delete("all")
        w, h = c.winfo_width() or 700, 110
        n = len(curve)
        s, e = self.times()
        fps = int(self.fps.get())
        x0 = s * fps / max(n, 1) * w
        x1 = (e * fps / max(n, 1) * w) if e is not None else w
        c.create_rectangle(x0, 0, x1, h, fill="#2a2a55", outline="")
        step = max(1, n // w)
        pts = []
        for i in range(0, n, step):
            pts += [i / float(n) * w, h - 6 - float(curve[i]) * (h - 12)]
        if len(pts) >= 4:
            c.create_line(*pts, fill="#ff4d6d")
        self.status.config(text="Reaction ready (%d frames). Highlighted area = where the effect reacts." % n)

    def preview(self):
        try:
            img = R.first_frame(self.media.get())
            out = R.apply_all(img, self.current(), 1.0, 0.0)
        except Exception as ex:
            return messagebox.showerror("BeatForge", str(ex))
        self._photo = ImageTk.PhotoImage(out.resize((out.width * 240 // max(out.height, 1), 240)))
        self.prev.config(image=self._photo)

    def export(self):
        try:
            media, aud, fps, r = self.media.get(), self.audio.get(), int(self.fps.get()), self.current()
            s, e = self.times()
            if not media:
                raise ValueError("Pick a video or image first.")
        except Exception as ex:
            return messagebox.showerror("BeatForge", str(ex))
        out = filedialog.asksaveasfilename(defaultextension=".mp4", filetypes=[("MP4", "*.mp4")])
        if not out:
            return
        self.cancel_flag = False
        self.status.config(text="Rendering...")
        prog = lambda v: self.q.put(("prog", v))
        self.run_bg(lambda: R.render(media, aud, out, r, fps=fps, start=s, end=e, progress=prog,
                                     cancel=lambda: self.cancel_flag),
                    lambda p: (self.status.config(text="Done: " + p), messagebox.showinfo("BeatForge", "Saved:\n" + p)))


def main():
    App().mainloop()
