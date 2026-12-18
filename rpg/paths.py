"""
Echoes of Asterra - Centralized Path & Storage Resolution Engine
Manages path discovery for assets, persistent game saves, and runtime data.
Ensures full compatibility between native development runs, packaged
PyInstaller standalone binaries (frozen mode), and browser environments.
"""
import os
import sys

# Compute project root (echoes-of-asterra/)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_persistent_data_dir() -> str:
    """
    Returns the persistent directory for player data, save files, and configuration.

    In development / source mode, persistent data is stored in the project root (BASE_DIR).
    Packaged builds use the platform user-data directory so the game never writes next to
    a (possibly read-only or code-signed) executable:
    - Windows: %APPDATA%/EchoesOfAsterra
    - macOS:   ~/Library/Application Support/EchoesOfAsterra
    - Linux:   $XDG_DATA_HOME/echoes-of-asterra or ~/.local/share/echoes-of-asterra
    """
    if not getattr(sys, "frozen", False):
        return BASE_DIR

    app_dir = "EchoesOfAsterra"
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.join(os.path.expanduser("~"), "Library", "Application Support")
        app_dir = "EchoesOfAsterra"
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
        app_dir = "echoes-of-asterra"
    return os.path.join(base, app_dir)


def get_saves_dir() -> str:
    """
    Returns the persistent directory path for save game files and ensures it exists.
    """
    saves_dir = os.path.join(get_persistent_data_dir(), "saves")
    os.makedirs(saves_dir, exist_ok=True)
    return saves_dir


def get_save_file_path(filename: str) -> str:
    """
    Resolves the absolute path for a specific persistent save file.
    """
    return os.path.join(get_saves_dir(), filename)
