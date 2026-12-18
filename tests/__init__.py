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
