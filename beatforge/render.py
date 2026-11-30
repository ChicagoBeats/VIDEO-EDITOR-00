"""Render an image + audio with a Reactor applied. Highlight a range with start/end."""
import subprocess
from PIL import Image
from .audio import reaction_curve
from .effects import pump, earthquake

EFFECTS = {"pump": pump.apply, "earthquake": earthquake.apply}


def _apply_all(frame, reactor, amount, t):
    for fx in reactor.effects:
        fn = EFFECTS[fx["effect"]]
        if fx["effect"] == "earthquake":
            frame = fn(frame, amount, t, **fx.get("params", {}))
        else:
            frame = fn(frame, amount, **fx.get("params", {}))
    return frame


def render_image(image_path, audio_path, out_path, reactor, fps=30, size=(1080, 1080), start=0.0, end=None):
    """Static image + audio -> music video. Effect only reacts between start and end (seconds)."""
    curve = reaction_curve(audio_path, fps, reactor.band, reactor.attack_ms, reactor.release_ms, reactor.sensitivity)
    base = Image.open(image_path).convert("RGB").resize(size)
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % size,
           "-r", str(fps), "-i", "-", "-i", audio_path, "-c:v", "libx264", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-shortest", out_path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i, a in enumerate(curve):
        t = i / fps
        active = t >= start and (end is None or t <= end)
        a = 0.0 if (not active or a < reactor.threshold) else float(a)
        proc.stdin.write(_apply_all(base, reactor, a, t).tobytes())
    proc.stdin.close()
    proc.wait()
