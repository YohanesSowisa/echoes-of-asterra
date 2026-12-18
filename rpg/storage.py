"""
Echoes of Asterra - Persistent JSON Storage
Routes small JSON state files to localStorage on WASM and to atomic files on desktop.
Used by achievements, bestiary, mythos history, and user settings.
"""
import json
import logging
import os
import sys
from typing import Any

logger = logging.getLogger("Storage")


def _wasm_storage_key(path: str) -> str:
    """Returns the localStorage key used for a given virtual file path."""
    return f"asterra_{os.path.basename(path)}"


def load_json(path: str, default: Any = None) -> Any:
    """Loads JSON from localStorage (WASM) or a file (desktop)."""
    if sys.platform == "emscripten":
        try:
            import platform
            raw = platform.window.localStorage.getItem(_wasm_storage_key(path))
            return json.loads(raw) if raw else default
        except Exception as e:
            logger.warning("WASM: failed to read %s: %s", path, e)
            return default

    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.warning("Failed to read %s: %s", path, e)
        return default


def save_json(path: str, data: Any) -> bool:
    """Saves JSON to localStorage (WASM) or atomically to a file (desktop)."""
    if sys.platform == "emscripten":
        try:
            import platform
            platform.window.localStorage.setItem(_wasm_storage_key(path), json.dumps(data))
            return True
        except Exception as e:
            logger.warning("WASM: failed to write %s: %s", path, e)
            return False

    tmp_path = f"{path}.tmp"
    try:
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
        return True
    except Exception as e:
        logger.warning("Failed to write %s: %s", path, e)
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        return False
