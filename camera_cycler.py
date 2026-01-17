"""
Camera cycling logic for iRacing Camera Director
"""

import random
import time
import threading
from typing import Callable, Optional

from iracing_client import iRacingClient
from models import CameraGroup, CycleMode, CyclePattern


class CameraCycler:
    """Handles automatic camera cycling between groups"""

    def __init__(
        self,
        client: iRacingClient,
        primary_group: CameraGroup,
        occasional_group: CameraGroup,
        pattern: CyclePattern,
        on_camera_change: Optional[Callable[[str, str], None]] = None,
    ):
        self._client = client
        self._primary_group = primary_group
        self._occasional_group = occasional_group
        self._pattern = pattern
        self._on_camera_change = on_camera_change

        # State
        self._running = False
        self._paused = False
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

        # Cycling state
        self._current_camera = ""
        self._current_group = "primary"
        self._primary_cycle_count = 0
        self._last_switch_time = 0.0
        self._in_occasional = False
        self._occasional_start_time = 0.0

        # Sequential mode indices
        self._primary_index = 0
        self._occasional_index = 0

        # Available camera IDs (populated at start)
        self._camera_ids: dict[str, int] = {}
        self._valid_primary: list[tuple[str, int]] = []
        self._valid_occasional: list[tuple[str, int]] = []

    def update_config(
        self,
        primary_group: CameraGroup,
        occasional_group: CameraGroup,
        pattern: CyclePattern,
    ) -> None:
        """Update cycling configuration (can be called while running)"""
        self._primary_group = primary_group
        self._occasional_group = occasional_group
        self._pattern = pattern
        self._validate_cameras()

    def _validate_cameras(self) -> None:
        """Validate configured cameras against available cameras"""
        self._camera_ids = self._client.get_cameras()

        # Build valid primary camera list
        self._valid_primary = []
        for cam_name in self._primary_group.cameras:
            for available_name, cam_id in self._camera_ids.items():
                if available_name.lower() == cam_name.lower():
                    self._valid_primary.append((available_name, cam_id))
                    break

        # Build valid occasional camera list
        self._valid_occasional = []
        for cam_name in self._occasional_group.cameras:
            for available_name, cam_id in self._camera_ids.items():
                if available_name.lower() == cam_name.lower():
                    self._valid_occasional.append((available_name, cam_id))
                    break

        # Reset indices if out of bounds
        if self._primary_index >= len(self._valid_primary):
            self._primary_index = 0
        if self._occasional_index >= len(self._valid_occasional):
            self._occasional_index = 0

    def start(self) -> bool:
        """Start camera cycling"""
        if self._running:
            return True

        if not self._client.is_connected():
            return False

        self._validate_cameras()

        if not self._valid_primary:
            return False

        self._running = True
        self._paused = False
        self._stop_event.clear()
        self._last_switch_time = time.time()
        self._primary_cycle_count = 0
        self._in_occasional = False

        # Start with first primary camera
        self._switch_to_next_primary()

        # Start background thread
        self._thread = threading.Thread(target=self._cycle_loop, daemon=True)
        self._thread.start()

        return True

    def stop(self) -> None:
        """Stop camera cycling"""
        self._running = False
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self._thread = None

    def pause(self) -> None:
        """Pause cycling (stay on current camera)"""
        self._paused = True

    def resume(self) -> None:
        """Resume cycling"""
        self._paused = False
        self._last_switch_time = time.time()

    def is_running(self) -> bool:
        """Check if cycling is active"""
        return self._running

    def is_paused(self) -> bool:
        """Check if cycling is paused"""
        return self._paused

    def next_camera(self) -> None:
        """Manually skip to the next camera"""
        if not self._running or not self._client.is_connected():
            return

        if self._in_occasional:
            # Exit occasional mode, go to next primary
            self._in_occasional = False
            self._switch_to_next_primary()
        else:
            self._switch_to_next_primary()

        self._last_switch_time = time.time()

    def get_current_camera(self) -> str:
        """Get the name of the current camera"""
        return self._current_camera

    def get_current_group(self) -> str:
        """Get the current group ('primary' or 'occasional')"""
        return self._current_group

    def get_time_until_next(self) -> int:
        """Get seconds until next camera switch"""
        if not self._running or self._paused:
            return 0

        elapsed = time.time() - self._last_switch_time

        if self._in_occasional:
            remaining = self._occasional_group.interval - elapsed
        else:
            remaining = self._primary_group.interval - elapsed

        return max(0, int(remaining))

    def _cycle_loop(self) -> None:
        """Background thread loop for camera cycling"""
        while self._running and not self._stop_event.is_set():
            if self._paused:
                time.sleep(0.1)
                continue

            if not self._client.is_connected():
                time.sleep(0.5)
                continue

            now = time.time()

            # Currently showing occasional camera
            if self._in_occasional:
                if now - self._last_switch_time >= self._occasional_group.interval:
                    # Done with occasional, back to primary
                    self._in_occasional = False
                    self._switch_to_next_primary()
                    self._last_switch_time = now
            else:
                # In primary mode, check if time to switch
                if now - self._last_switch_time >= self._primary_group.interval:
                    self._primary_cycle_count += 1

                    # Time for occasional camera?
                    cycles_needed = self._pattern.primary_cycles_before_occasional
                    if (
                        self._primary_cycle_count >= cycles_needed
                        and self._valid_occasional
                    ):
                        self._primary_cycle_count = 0
                        self._switch_to_occasional()
                        self._in_occasional = True
                    else:
                        self._switch_to_next_primary()

                    self._last_switch_time = now

            time.sleep(0.1)

    def _switch_to_next_primary(self) -> None:
        """Switch to the next primary camera"""
        if not self._valid_primary:
            return

        if self._primary_group.mode == CycleMode.RANDOM:
            name, cam_id = random.choice(self._valid_primary)
        else:
            # Sequential
            name, cam_id = self._valid_primary[self._primary_index]
            self._primary_index = (self._primary_index + 1) % len(self._valid_primary)

        self._client.switch_camera_current_car(cam_id)
        self._current_camera = name
        self._current_group = "primary"

        if self._on_camera_change:
            self._on_camera_change(name, "primary")

    def _switch_to_occasional(self) -> None:
        """Switch to an occasional camera"""
        if not self._valid_occasional:
            return

        if self._occasional_group.mode == CycleMode.RANDOM:
            name, cam_id = random.choice(self._valid_occasional)
        else:
            # Sequential
            name, cam_id = self._valid_occasional[self._occasional_index]
            self._occasional_index = (self._occasional_index + 1) % len(
                self._valid_occasional
            )

        self._client.switch_camera_current_car(cam_id)
        self._current_camera = name
        self._current_group = "occasional"

        if self._on_camera_change:
            self._on_camera_change(name, "occasional")
