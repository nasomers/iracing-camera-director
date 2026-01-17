"""
Data models for iRacing Camera Director
"""

from dataclasses import dataclass, field
from typing import Optional
from enum import Enum


class CycleMode(Enum):
    SEQUENTIAL = "sequential"
    RANDOM = "random"


@dataclass
class CameraGroup:
    """Configuration for a camera group"""
    name: str
    cameras: list[str] = field(default_factory=list)
    interval: int = 20  # seconds
    mode: CycleMode = CycleMode.SEQUENTIAL

    def to_dict(self) -> dict:
        return {
            "cameras": self.cameras,
            "interval": self.interval,
            "mode": self.mode.value,
        }

    @classmethod
    def from_dict(cls, name: str, data: dict) -> "CameraGroup":
        return cls(
            name=name,
            cameras=data.get("cameras", []),
            interval=data.get("interval", 20),
            mode=CycleMode(data.get("mode", "sequential")),
        )


@dataclass
class CyclePattern:
    """Configuration for the cycling pattern between groups"""
    primary_cycles_before_occasional: int = 5

    def to_dict(self) -> dict:
        return {
            "primary_cycles_before_occasional": self.primary_cycles_before_occasional,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "CyclePattern":
        return cls(
            primary_cycles_before_occasional=data.get("primary_cycles_before_occasional", 5),
        )


@dataclass
class HotkeyConfig:
    """Configuration for optional global hotkeys"""
    enabled: bool = False
    start_stop: str = "ctrl+shift+f1"
    next_camera: str = "ctrl+shift+f2"
    pause_toggle: str = "ctrl+shift+f3"

    def to_dict(self) -> dict:
        return {
            "enabled": self.enabled,
            "start_stop": self.start_stop,
            "next_camera": self.next_camera,
            "pause_toggle": self.pause_toggle,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "HotkeyConfig":
        return cls(
            enabled=data.get("enabled", False),
            start_stop=data.get("start_stop", "ctrl+shift+f1"),
            next_camera=data.get("next_camera", "ctrl+shift+f2"),
            pause_toggle=data.get("pause_toggle", "ctrl+shift+f3"),
        )


@dataclass
class Driver:
    """Represents a driver in the session"""
    car_idx: int
    car_number: str
    car_number_raw: int
    name: str
    team: str = ""

    @property
    def display_name(self) -> str:
        if self.team:
            return f"#{self.car_number} - {self.name} | {self.team}"
        return f"#{self.car_number} - {self.name}"


@dataclass
class AppState:
    """Runtime state of the application"""
    # Connection state
    connected: bool = False
    current_track: str = ""
    session_type: str = ""

    # Available data
    available_cameras: dict[str, int] = field(default_factory=dict)  # name -> id
    drivers: list[Driver] = field(default_factory=list)

    # Following state
    followed_car_idx: Optional[int] = None
    followed_car_number: Optional[str] = None

    # Cycling state
    cycling_active: bool = False
    cycling_paused: bool = False
    current_camera: str = ""
    current_group: str = "primary"  # "primary" or "occasional"
    primary_cycle_count: int = 0
    last_switch_time: float = 0.0
    time_until_next: int = 0

    # Group state for sequential mode
    primary_camera_index: int = 0
    occasional_camera_index: int = 0


@dataclass
class Preset:
    """A saved configuration preset"""
    name: str
    created: str  # ISO format timestamp
    primary_group: CameraGroup = field(default_factory=lambda: CameraGroup("primary"))
    occasional_group: CameraGroup = field(default_factory=lambda: CameraGroup("occasional"))
    pattern: CyclePattern = field(default_factory=CyclePattern)
    last_followed_car: Optional[str] = None
    hotkeys: HotkeyConfig = field(default_factory=HotkeyConfig)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "created": self.created,
            "groups": {
                "primary": self.primary_group.to_dict(),
                "occasional": self.occasional_group.to_dict(),
            },
            "pattern": self.pattern.to_dict(),
            "last_followed_car": self.last_followed_car,
            "hotkeys": self.hotkeys.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Preset":
        groups = data.get("groups", {})
        return cls(
            name=data.get("name", "Unnamed"),
            created=data.get("created", ""),
            primary_group=CameraGroup.from_dict("primary", groups.get("primary", {})),
            occasional_group=CameraGroup.from_dict("occasional", groups.get("occasional", {})),
            pattern=CyclePattern.from_dict(data.get("pattern", {})),
            last_followed_car=data.get("last_followed_car"),
            hotkeys=HotkeyConfig.from_dict(data.get("hotkeys", {})),
        )
