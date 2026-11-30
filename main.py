"""Usage: python main.py image.png song.mp3 out.mp4 [preset.json] [start end]"""
import sys
from beatforge.reactor import Reactor
from beatforge.render import render_image

if __name__ == "__main__":
    img, aud, out = sys.argv[1:4]
    preset = sys.argv[4] if len(sys.argv) > 4 else "presets/bass_pump.json"
    start = float(sys.argv[5]) if len(sys.argv) > 5 else 0.0
    end = float(sys.argv[6]) if len(sys.argv) > 6 else None
    render_image(img, aud, out, Reactor.load(preset), start=start, end=end)
