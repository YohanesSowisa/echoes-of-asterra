"""Headless test-suite runner for Echoes of Asterra.

Initializes SDL dummy drivers and the async procedural asset pipeline once,
then discovers and runs the unittest suite. Exits non-zero on failure.

Usage:
    python tests/run_suite.py
"""
import asyncio
import os
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)


def main() -> int:
    os.chdir(REPO_ROOT)

    pygame.init()
    pygame.display.set_mode((64, 64))

    from rpg.animation import init_assets

    asyncio.run(init_assets())

    suite = unittest.TestLoader().discover("tests")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
