"""Shared headless bootstrap for the Echoes of Asterra test suite.

Importing any module under ``tests`` initializes SDL dummy drivers and the async
procedural asset pipeline exactly once, so every test module can run standalone
(``python -m unittest tests.test_save_migration``) as well as in discovery.
"""
import asyncio
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

_BOOTSTRAPPED = False


def ensure_headless_assets() -> None:
    """Initializes pygame, a dummy display, and procedural assets once per process."""
    global _BOOTSTRAPPED
    if _BOOTSTRAPPED:
        return

    if not pygame.get_init():
        pygame.init()
    if pygame.display.get_surface() is None:
        pygame.display.set_mode((64, 64))

    from rpg.animation import init_assets, entity_assets
    if not entity_assets:
        asyncio.run(init_assets())

    _BOOTSTRAPPED = True


ensure_headless_assets()


def _isolate_global_save_state() -> None:
    """Redirects global side-channel save files to a temp dir so tests are hermetic."""
    import atexit
    import shutil
    import tempfile

    tmp_root = tempfile.mkdtemp(prefix="asterra-tests-")
    tmp_saves = os.path.join(tmp_root, "saves")
    os.makedirs(tmp_saves, exist_ok=True)
    atexit.register(shutil.rmtree, tmp_root, True)

    from rpg import achievements, bestiary, memory, mythos, settings_store, social
    achievements.ACHIEVEMENTS_SAVE_PATH = os.path.join(tmp_saves, "achievements.json")
    bestiary.BESTIARY_SAVE_PATH = os.path.join(tmp_saves, "bestiary.json")
    mythos.MYTHOS_FILE_PATH = os.path.join(tmp_saves, "mythos_history.json")
    memory.MEMORIES_SAVE_PATH = os.path.join(tmp_saves, "memories.json")
    social.SOCIAL_SAVE_PATH = os.path.join(tmp_saves, "social_reputation.json")
    settings_store.SETTINGS_FILE_PATH = os.path.join(tmp_saves, "settings.json")

    # Save slots too, while keeping the ".../saves/<name>" suffix that path tests assert.
    import rpg.save
    rpg.save.get_save_file_path = lambda filename: os.path.join(tmp_saves, filename)


_isolate_global_save_state()
