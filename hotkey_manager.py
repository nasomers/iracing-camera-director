"""
Optional global hotkey management for iRacing Camera Director

Note: Global hotkeys are disabled by default to avoid conflicts with
iRacing and other applications. Users can opt-in via the GUI.
"""

from typing import Callable, Optional

try:
    import keyboard
    KEYBOARD_AVAILABLE = True
except ImportError:
    KEYBOARD_AVAILABLE = False

from models import HotkeyConfig


class HotkeyManager:
    """Manages optional global hotkeys for camera control"""

    def __init__(
        self,
        on_start_stop: Optional[Callable[[], None]] = None,
        on_next_camera: Optional[Callable[[], None]] = None,
        on_pause_toggle: Optional[Callable[[], None]] = None,
    ):
        self._on_start_stop = on_start_stop
        self._on_next_camera = on_next_camera
        self._on_pause_toggle = on_pause_toggle

        self._enabled = False
        self._config = HotkeyConfig()
        self._registered_hotkeys: list[str] = []

    def is_available(self) -> bool:
        """Check if the keyboard library is available"""
        return KEYBOARD_AVAILABLE

    def is_enabled(self) -> bool:
        """Check if hotkeys are currently enabled"""
        return self._enabled and KEYBOARD_AVAILABLE

    def enable(self, config: HotkeyConfig) -> bool:
        """Enable global hotkeys with the given configuration"""
        if not KEYBOARD_AVAILABLE:
            return False

        # Disable existing hotkeys first
        self.disable()

        self._config = config

        if not config.enabled:
            return False

        try:
            # Register start/stop hotkey
            if config.start_stop and self._on_start_stop:
                keyboard.add_hotkey(config.start_stop, self._on_start_stop)
                self._registered_hotkeys.append(config.start_stop)

            # Register next camera hotkey
            if config.next_camera and self._on_next_camera:
                keyboard.add_hotkey(config.next_camera, self._on_next_camera)
                self._registered_hotkeys.append(config.next_camera)

            # Register pause toggle hotkey
            if config.pause_toggle and self._on_pause_toggle:
                keyboard.add_hotkey(config.pause_toggle, self._on_pause_toggle)
                self._registered_hotkeys.append(config.pause_toggle)

            self._enabled = True
            return True

        except Exception as e:
            print(f"Error registering hotkeys: {e}")
            self.disable()
            return False

    def disable(self) -> None:
        """Disable all global hotkeys"""
        if not KEYBOARD_AVAILABLE:
            return

        for hotkey in self._registered_hotkeys:
            try:
                keyboard.remove_hotkey(hotkey)
            except (KeyError, ValueError):
                pass

        self._registered_hotkeys.clear()
        self._enabled = False

    def get_config(self) -> HotkeyConfig:
        """Get the current hotkey configuration"""
        return self._config

    def set_callbacks(
        self,
        on_start_stop: Optional[Callable[[], None]] = None,
        on_next_camera: Optional[Callable[[], None]] = None,
        on_pause_toggle: Optional[Callable[[], None]] = None,
    ) -> None:
        """Update callback functions"""
        self._on_start_stop = on_start_stop
        self._on_next_camera = on_next_camera
        self._on_pause_toggle = on_pause_toggle

        # Re-register if enabled
        if self._enabled:
            self.enable(self._config)
