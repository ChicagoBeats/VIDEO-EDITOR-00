# BeatForge (working title)

Video editor for fast content creation. Audio drives effects automatically: **no keyframes**.

## Core idea
`audio -> band filter -> envelope (attack/release) -> auto-normalize -> 0..1 reaction per frame -> effect parameters`

A **Reactor** (JSON preset in `/presets`) saves the whole setup so you can reuse or randomize it.

## Roadmap
1. [x] Audio analysis, Reactor presets, pump + earthquake prototypes (this commit)
2. [ ] Timeline editor UI, highlight a range to apply a Reactor
3. [ ] Auto-captions (Whisper) + caption designs (`/captions`)
4. [ ] Translation module (optional)
5. [ ] Effects and transitions library (`/effects`)
6. [ ] Ducking

## Run the prototype
Install Python 3.8+, FFmpeg (on PATH), then `pip install -r requirements.txt`.

    python main.py cover.png song.mp3 out.mp4 presets/bass_pump.json
    python main.py cover.png song.mp3 out.mp4 presets/hard_quake.json 10 25   # react only 10s-25s

Targets Windows 7/8: dependencies are kept minimal and Python 3.8-compatible.
