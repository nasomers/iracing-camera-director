"""
Configuration constants and paths for iRacing Camera Director
"""

from pathlib import Path

# Application info
APP_NAME = "iRacing Camera Director"
APP_VERSION = "1.0.0"

# Paths
CONFIG_DIR = Path.home() / ".iracing_camera_director"
PRESETS_DIR = CONFIG_DIR / "presets"

# Ensure directories exist
CONFIG_DIR.mkdir(parents=True, exist_ok=True)
PRESETS_DIR.mkdir(parents=True, exist_ok=True)

# Default cycling configuration
DEFAULT_PRIMARY_INTERVAL = 20  # seconds
DEFAULT_OCCASIONAL_INTERVAL = 60  # seconds
DEFAULT_PRIMARY_CYCLES_BEFORE_OCCASIONAL = 5

# Default camera groups
DEFAULT_PRIMARY_CAMERAS = ["Gyro", "Cockpit"]
DEFAULT_OCCASIONAL_CAMERAS = ["TV1", "TV2", "TV3", "Blimp", "Chase"]

# Default hotkeys (disabled by default)
DEFAULT_HOTKEYS = {
    "enabled": False,
    "start_stop": "ctrl+shift+f1",
    "next_camera": "ctrl+shift+f2",
    "pause_toggle": "ctrl+shift+f3",
}

# GUI settings
WINDOW_WIDTH = 700
WINDOW_HEIGHT = 850
UPDATE_INTERVAL_MS = 100  # GUI update interval

# Connection settings
CONNECTION_TIMEOUT_SECONDS = 30
RECONNECT_DELAY_SECONDS = 2
