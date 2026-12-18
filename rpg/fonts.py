"""
Echoes of Asterra - Shared Font Cache
Avoids creating pygame.font.Font objects inside per-frame draw/update loops.
"""
import pygame

_FONT_CACHE = {}


def get_font(size: int, path: str = None) -> pygame.font.Font:
    """Returns a cached font for (path, size). Falls back to SysFont if the TTF fails."""
    key = (path, size)
    font = _FONT_CACHE.get(key)
    if font is None:
        if path:
            try:
                font = pygame.font.Font(path, size)
            except Exception:
                font = pygame.font.SysFont("Arial", size)
        else:
            font = pygame.font.Font(None, size)
        _FONT_CACHE[key] = font
    return font
