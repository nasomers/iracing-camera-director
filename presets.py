"""
Preset save/load functionality for iRacing Camera Director
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from config import PRESETS_DIR
from models import Preset, CameraGroup, CyclePattern, HotkeyConfig, CycleMode


def get_preset_path(name: str) -> Path:
    """Get the file path for a preset by name"""
    # Sanitize the name for filesystem
    safe_name = "".join(c for c in name if c.isalnum() or c in " -_").strip()
    return PRESETS_DIR / f"{safe_name}.json"


def list_presets() -> list[str]:
    """List all available preset names"""
    presets = []
    if PRESETS_DIR.exists():
        for file in PRESETS_DIR.glob("*.json"):
            presets.append(file.stem)
    return sorted(presets)


def save_preset(preset: Preset) -> bool:
    """Save a preset to disk"""
    try:
        path = get_preset_path(preset.name)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(preset.to_dict(), f, indent=2)
        return True
    except Exception as e:
        print(f"Error saving preset: {e}")
        return False


def load_preset(name: str) -> Optional[Preset]:
    """Load a preset from disk by name"""
    try:
        path = get_preset_path(name)
        if not path.exists():
            return None

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return Preset.from_dict(data)
    except Exception as e:
        print(f"Error loading preset: {e}")
        return None


def delete_preset(name: str) -> bool:
    """Delete a preset from disk"""
    try:
        path = get_preset_path(name)
        if path.exists():
            path.unlink()
            return True
        return False
    except Exception as e:
        print(f"Error deleting preset: {e}")
        return False


def create_default_preset(name: str = "Default") -> Preset:
    """Create a new preset with default values"""
    from config import (
        DEFAULT_PRIMARY_CAMERAS,
        DEFAULT_OCCASIONAL_CAMERAS,
        DEFAULT_PRIMARY_INTERVAL,
        DEFAULT_OCCASIONAL_INTERVAL,
        DEFAULT_PRIMARY_CYCLES_BEFORE_OCCASIONAL,
    )

    return Preset(
        name=name,
        created=datetime.now().isoformat(),
        primary_group=CameraGroup(
            name="primary",
            cameras=DEFAULT_PRIMARY_CAMERAS.copy(),
            interval=DEFAULT_PRIMARY_INTERVAL,
            mode=CycleMode.SEQUENTIAL,
        ),
        occasional_group=CameraGroup(
            name="occasional",
            cameras=DEFAULT_OCCASIONAL_CAMERAS.copy(),
            interval=DEFAULT_OCCASIONAL_INTERVAL,
            mode=CycleMode.RANDOM,
        ),
        pattern=CyclePattern(
            primary_cycles_before_occasional=DEFAULT_PRIMARY_CYCLES_BEFORE_OCCASIONAL,
        ),
        hotkeys=HotkeyConfig(),
    )
