# AGENTS.md

Python 3.10+ / `pygame-ce` top-down action RPG. `rpg/` is the entire game package; `main.py` is the only entrypoint.

## Commands

- Install: `pip install -r requirements.txt`; build/web tools: `pip install -r requirements-dev.txt`
- Run: `python3 main.py` from the repo root (`main.py` adds the root to `sys.path`)
- Syntax check: `python3 -m py_compile main.py rpg/*.py rpg/services/*.py tests/*.py`
- Web build: `python -m pygbag --disable-sound-format-error .`, then open `http://localhost:8000/`
- Standalone: `pyinstaller EchoesOfAsterra.spec` (CI uses per-OS onefile commands in `.github/workflows/build.yml`)
- Tooling config lives in `pyproject.toml` (pytest, coverage, ruff); the unittest suite remains the verification gate. CI targets Python 3.11 while the README states 3.10+.

## Tests

Tests use `unittest` (no pytest config) and need headless SDL: set `SDL_VIDEODRIVER=dummy` and `SDL_AUDIODRIVER=dummy` before importing pygame.

`rpg.animation.init_assets()` is **async** and requires a display. Several test modules still call it synchronously, so plain `python3 -m unittest discover -s tests` currently fails with `Assets not initialized!` (44 failures at the time of writing). Use this bootstrap, which initializes assets once in-process:

```bash
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python3 - <<'PY'
import asyncio, pygame, unittest
pygame.init()
pygame.display.set_mode((64, 64))
from rpg.animation import init_assets
asyncio.run(init_assets())
suite = unittest.TestLoader().discover("tests")
raise SystemExit(not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful())
PY
```

- Non-`Game` test: `SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python3 -m unittest tests.test_services -v`
- For one `Game`-based test, use the bootstrap above with `loadTestsFromName("tests.test_x")`.
- New features are expected to add a `tests/test_<subsystem>_phaseN.py` module; existing suites are grouped by expansion phase.

## Architecture

- `Game` (`rpg/game/`) owns the state machine, `EventBus`, and every manager. `Game.__init__` raises unless `init_assets()` has been awaited; `main.py` drives `Game.update()` / `Game.draw()` from an async loop.
- `LivingWorldManager` (`rpg/living_world.py`) runs the living simulation each frame and registers day-tick handlers. `WorldManager` (`rpg/world/`) loads maps and spawns entities; `MapGenerator` (`rpg/map_loader.py`) procedurally creates missing map JSON.
- Services live in `rpg/services/` and are injected through `ServiceContainer`; access them as `game.services.*`.
- Cross-system communication goes through `EventBus` topics (`enemy_killed`, `quest_completed`, `day_changed`, ...). Prefer events over direct imports to avoid cycles.
- Wiring a new subsystem usually means: construct it in `Game.__init__`, update it in `Game.update` (or the day tick), add HUD/UI in `rpg/ui/`, and wire save/load.

## Persistence

- `rpg/save.py` has `SAVE_SCHEMA_VERSION` (currently 10) and `migrate_save`. `save_game` / `load_game` explicitly list every manager's `to_dict` / `from_dict`; add new persisted state to both, bump the schema, and add a migration test.
- Saves live in `saves/` at the repo root during development, and next to the executable when frozen (`rpg/paths.py`). `saves/` is gitignored.

## Generated Assets (gitignored)

- `rpg/animation.py` procedurally renders sprites/tiles/UI, `rpg/sound.py` synthesizes WAVs, and `MapGenerator` writes `assets/maps/*.json`. Only `assets/fonts/` and `assets/manifest.json` are tracked. Do not commit generated files.
- Caches are load-if-present. After changing generation code, delete `assets/sprites`, `assets/tiles`, `assets/ui` (visuals) or the affected `assets/maps/*.json`; bump `ASSET_VERSION` in `rpg/sound.py` for audio.
- `assets/manifest.json` references textures/fonts that may not exist; `AssetService` returns fallbacks, so don't assume manifest paths are real files.

## Conventions

- Mandatory release protocol (`handover.md`): bump `GAME_VERSION` in `rpg/constants.py` (semver), add a top entry to `update_logs.md` as `yyyy-mm-dd hh:mm:ss WIB`, and sync the version/features/test status in `README.md` and `handover.md`. Do not run `git commit`.
- `README.md`, `handover.md`, and `update_logs.md` are mostly Indonesian; code, comments, docstrings, and test names are English. Keep that split.
- UI uses one exclusive panel at a time and freezes player movement while panels, dialogue, or the shop are open (`rpg/ui/`, `rpg/player.py`). Preserve this when adding panels.
- Pygbag/WASM constraints: call `pygame.mixer.pre_init(...)` before `pygame.init()`, do not use `SCALED` display mode, `SysFont` is monkey-patched in `main.py`, and long startup work must yield with `await asyncio.sleep(0)`. Avoid blocking loops in the frame loop.
- Reference docs: `README.md` (controls/features), `handover.md` (architecture, dependency map, release protocol), `update_logs.md` (history).
