"""
Echoes of Asterra - Persistent User Settings
Stores audio, FPS, difficulty, dialogue speed, and HUD preferences across launches.
"""
import logging
from typing import Any, Dict

from rpg.paths import get_save_file_path
from rpg import storage

logger = logging.getLogger("SettingsStore")

SETTINGS_FILE_PATH = get_save_file_path("settings.json")

DEFAULTS: Dict[str, Any] = {
    "music_volume": 0.4,
    "sfx_volume": 0.6,
    "target_fps": 60,
    "dialogue_speed": "normal",
    "difficulty_profile": "normal",
    "hud_mode": "full",
}


def load_settings() -> Dict[str, Any]:
    """Loads persisted settings, filling missing keys with defaults."""
    data = storage.load_json(SETTINGS_FILE_PATH, default={})
    if not isinstance(data, dict):
        return dict(DEFAULTS)
    merged = dict(DEFAULTS)
    merged.update({k: v for k, v in data.items() if k in DEFAULTS})
    return merged


def save_settings(settings: Dict[str, Any]) -> bool:
    """Persists the known settings keys."""
    payload = {k: settings.get(k, v) for k, v in DEFAULTS.items()}
    return storage.save_json(SETTINGS_FILE_PATH, payload)
