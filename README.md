# 3-Lane Highway Car Game

A 2D 3-lane highway car-dodging game built with **Python** and **Pygame**, supporting both desktop execution and **WebAssembly (browser / Netlify)** deployment via `pygbag`.

- **Developed by:** Pranto Mallik  
- **Student ID:** 261001006  
- **University:** Green University  

---

## Main Features
- **3-Lane Road & Smooth Lane Changing:** Drive across 3 distinct lanes (`Left` / `Right` Arrow, `A` / `D`, `1` / `2` / `3`, or mouse click) with smooth interpolation, steering tilt animation, and headlight beams.
- **Lively Roadside Environment:** Grassy shoulders, tiled sidewalks, alternating red-and-white curbs, lampposts, 5 types of roadside plants/trees (`round_tree`, `pine_tree`, `palm_tree`, `bush`, `flowers`), and animated walking pedestrians (`Pedestrian`).
- **Traffic & Crash = Game Over:** 5 enemy vehicle types (`sedan`, `taxi`, `sports`, `suv`, `truck`) with fair lane spawning so all 3 lanes are never blocked simultaneously. Colliding with traffic triggers sparks/smoke particles, screen shake, and the Game Over screen.
- **Gradual Speed & Level Progression:** Speed and level scale smoothly as your score grows, showing a **LEVEL UP!** banner at each milestone.
- **Procedural Sound Effects:** Synthesized audio for lane changes, level-ups, and crashes generated in code (`sounds.py`) with no external audio files required.
- **High Score Persistence:** Saved to `highscore.json` on desktop and browser `localStorage` when running online.
- **Zero External Assets:** All cars, scenery, pedestrians, UI cards, and sound effects are rendered/generated purely in Python.

---

## Project Architecture (Module Breakdown)

| File | Role | Key Classes / Functions |
| :--- | :--- | :--- |
| `game_logic.py` | Core game state, physics, spawning, collision, progression, and score saving (pure logic, independent of Pygame rendering) | `PlayerCar`, `EnemyCar`, `RectBox`, `SceneryObject`, `Pedestrian`, `Particle`, `GameState`, `load_high_score()`, `save_high_score()` |
| `main.py` | 60 FPS async game loop, keyboard/mouse input handling, and all 2D vector graphics rendering | `CarGameRenderer`, `_draw_road_and_verges()`, `_draw_scenery()`, `_draw_pedestrians()`, `_draw_car_surface()`, `_draw_hud()`, `async def main()` |
| `sounds.py` | Runtime procedural audio synthesis and mute control | `SoundManager`, `ensure_ready()`, `_make_tone_sweep()`, `_make_chime()`, `_make_crash_noise()` |
| `build_web.py` | Stages `main.py`, `game_logic.py`, and `sounds.py` cleanly and builds the static WebAssembly bundle using `pygbag` | `main()` → outputs `build/web/` and `build/web.zip` |
| `test_game.py` | Automated unit tests and headless Pygame render smoke tests | `CarGameTests` (7 tests) |
| `run_game.bat` | One-click Windows launcher using `.venv\Scripts\python.exe` | — |

---

## How the Code Works (For Project Explanation & Viva)

1. **Road & 3-Lane Coordinate System (`game_logic.py`):**
   - Window size is `800 x 700` (`SCREEN_WIDTH = 800`, `SCREEN_HEIGHT = 700`).
   - The asphalt road spans `x = 205` to `x = 595` (`ROAD_WIDTH = 390`), divided into `3` lanes of `130 px` each, with lane centers at `LANE_CENTERS = [270, 400, 530]`.
   - Left and right grass/sidewalk zones (`x < 205` and `x > 595`) are reserved for trees, plants, lampposts, and pedestrians so they never interfere with traffic lanes.

2. **Smooth Lane Switching (`PlayerCar` in `game_logic.py`):**
   - Pressing Left/Right updates `player.lane` (`0`, `1`, or `2`).
   - Every frame, `PlayerCar.update(dt)` smoothly moves `player.x` toward `LANE_CENTERS[player.lane]` using delta time (`dt`) and adjusts `tilt_deg` (clamped between `-14.0` and `14.0` degrees) for a natural steering feel.

3. **Roadside Trees, Plants & Walking People (`_make_scenery_object`, `_make_pedestrian`, `_draw_scenery`, `_draw_pedestrians`):**
   - Scenery objects (`round_tree`, `pine_tree`, `palm_tree`, `bush`, `flowers`) scroll downward at `road_speed` and wrap back to the top once off-screen.
   - Pedestrians walk along both sidewalks (`walk_dir` of `-1` or `+1`) with swinging arms and legs driven by `math.sin(ped.phase)`.

4. **Fair Traffic Spawning & Non-Overlapping Lanes (`_is_lane_safe_to_spawn`, `spawn_enemy_car`, `GameState.update`):**
   - Before spawning an enemy car, `_is_lane_safe_to_spawn()` checks same-lane clearance and ensures fewer than `3` lanes are occupied in the same vertical band (`len(blocked_lanes) < LANE_COUNT`), preventing impossible walls.
   - During updates, cars in the same lane maintain a minimum gap so faster-approaching vehicles do not stack on top of slower ones.

5. **Collision Detection & Game Over (`RectBox.overlaps`, `_trigger_crash`):**
   - Both `PlayerCar.hitbox()` and `EnemyCar.hitbox()` return slightly inset bounding boxes (`RectBox`) for fair, accurate AABB collision detection.
   - On impact, `_trigger_crash()` sets `status = "game_over"`, activates screen shake (`shake_timer = 0.45`), spawns `36` spark/smoke `Particle` objects, plays the crash sound, and updates the high score.

6. **Gradual Speed & Level Progression (`compute_target_speed`, `compute_level`):**
   - Score increases continuously with distance traveled (`scroll_delta * 0.055`) plus `+12.0` bonus points for every car safely overtaken.
   - Speed scales smoothly from `BASE_ROAD_SPEED = 290.0` up to `MAX_ROAD_SPEED = 860.0` via `min(860.0, 290.0 + score * 0.24)`.
   - Level increases every `220` points (`1 + int(score // 220)`), triggering a **LEVEL UP!** banner and chime.

7. **Procedural Audio (`SoundManager` in `sounds.py`):**
   - Uses `array.array("h")` and `math.sin` to synthesize PCM buffers for lane-switch sweeps, level-up chords, and low-pass filtered crash noise—making the project lightweight and portable.
   - `ensure_ready()` retries mixer initialization after user interaction to comply with browser autoplay policies.

8. **Desktop + Browser Compatibility (`main.py` & `build_web.py`):**
   - The game loop is written as `async def main()` yielding `await asyncio.sleep(0)` each frame so it runs natively on desktop Python and inside WebAssembly via `pygbag`.

---

## Controls
- `Left` / `Right` Arrow or `A` / `D` (or `1` / `2` / `3`, or mouse click): Change lanes
- `SPACE` / `ENTER`: Start game / Play again after Game Over (`R` also restarts)
- `P`: Pause / Resume
- `M`: Mute / Unmute sound
- `ESC`: Quit (desktop)

---

## How to Run Locally
```bash
pip install pygame
python main.py
```
On Windows, you can also double-click `run_game.bat`.

## Build for Web (Netlify / itch.io)
```bash
pip install pygbag
python build_web.py
```
- Deploy the `build/web/` folder to **Netlify Drop** (`https://app.netlify.com/drop`) or connect this GitHub repo to Netlify with **Publish directory:** `build/web` (leave build command empty).
- Or upload `build/web.zip` to itch.io (HTML5 project).

## Run Automated Tests
```bash
python -m unittest -v test_game.py
```
Covers 7 test cases: 3-lane switching, collision & particle spawn, gradual speed/level scaling, off-road scenery/pedestrian placement, fair spawn guarantee, high-score persistence, and headless Pygame rendering across all game states.

---

## Quick Viva Q&A Summary
- **Why use `dt` (delta time)?** Multiplying movement by `dt` (`clock.tick(60) / 1000.0`) keeps car speed consistent regardless of frame-rate variations across different computers.
- **How is unfair 3-lane blocking prevented?** `_is_lane_safe_to_spawn()` verifies that at most 2 lanes are occupied within the spawn safety band before adding a new vehicle.
- **Why inset hitboxes?** Slightly smaller hitboxes (`pad_x`, `pad_y`) avoid frustrating edge-pixel collisions during close lane dodges.
- **Why `async def main()`?** `pygbag` executes Python in the browser's single-threaded JavaScript event loop, which requires `await asyncio.sleep(0)` every frame to yield control back to the browser.
