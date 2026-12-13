# 3-Lane Highway Car Game

A 2D 3-lane highway car dodging game built with Python and Pygame (desktop + WebAssembly browser support via `pygbag`).

**Developed by:** Pranto Mallik  
**ID:** 261001006  
**University:** Green University

## Features
- **3-Lane Driving:** Smooth lane changing with car tilt animations and glowing headlights.
- **Lively Roadside Scenery:** Trees (round, pine, palm), bushes, flowers, lampposts, and animated walking pedestrians along both sidewalks.
- **Traffic & Crash Detection:** Multiple vehicle types (`sedan`, `taxi`, `sports`, `suv`, `truck`) with fair lane spawning and crash particle effects.
- **Progressive Level & Speed:** Driving speed and level increase gradually as your score climbs.
- **Sound Effects & High Score:** Synthesized audio effects (`sounds.py`) and high score persistence (`highscore.json` on desktop, `localStorage` in browser).
- **Web / Netlify Ready:** Includes `build_web.py` using `pygbag` to generate a static browser bundle in `build/web/`.

## Controls
- `Left` / `Right` Arrow or `A` / `D` (or `1` / `2` / `3` or mouse click): Switch lanes
- `SPACE` / `ENTER`: Start game / Restart after Game Over (`R` also restarts)
- `P`: Pause / Resume
- `M`: Mute / Unmute sound

## Run Locally
```bash
pip install pygame
python main.py
```
Or double-click `run_game.bat` on Windows.

## Build for Web (Netlify / itch.io)
```bash
pip install pygbag
python build_web.py
```
This outputs the static web bundle to `build/web/` and `build/web.zip`.

## Run Tests
```bash
python -m unittest -v test_game.py
```
