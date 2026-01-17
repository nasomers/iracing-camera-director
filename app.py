"""
Main GUI application for iRacing Camera Director
"""

import customtkinter as ctk
from datetime import datetime
from tkinter import messagebox
from typing import Optional

from config import (
    APP_NAME,
    APP_VERSION,
    WINDOW_WIDTH,
    WINDOW_HEIGHT,
    UPDATE_INTERVAL_MS,
)
from models import (
    AppState,
    CameraGroup,
    CycleMode,
    CyclePattern,
    Driver,
    HotkeyConfig,
    Preset,
)
from iracing_client import iRacingClient
from camera_cycler import CameraCycler
from hotkey_manager import HotkeyManager
from presets import (
    list_presets,
    save_preset,
    load_preset,
    delete_preset,
    create_default_preset,
)


# Set appearance
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class CameraDirectorApp(ctk.CTk):
    """Main application window"""

    def __init__(self):
        super().__init__()

        self.title(f"{APP_NAME} v{APP_VERSION}")
        self.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.minsize(600, 700)

        # Initialize components
        self._client = iRacingClient()
        self._state = AppState()
        self._cycler: Optional[CameraCycler] = None
        self._hotkey_manager = HotkeyManager(
            on_start_stop=self._toggle_cycling,
            on_next_camera=self._next_camera,
            on_pause_toggle=self._toggle_pause,
        )

        # Current configuration
        self._primary_group = CameraGroup(
            name="primary", cameras=[], interval=20, mode=CycleMode.SEQUENTIAL
        )
        self._occasional_group = CameraGroup(
            name="occasional", cameras=[], interval=60, mode=CycleMode.RANDOM
        )
        self._pattern = CyclePattern()
        self._hotkey_config = HotkeyConfig()

        # Auto-reconnect flag
        self._auto_reconnect = ctk.BooleanVar(value=False)

        # Build UI
        self._create_widgets()

        # Start update loop
        self._schedule_update()

        # Handle window close
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _create_widgets(self):
        """Create all UI widgets"""
        # Main scrollable container
        self._main_frame = ctk.CTkScrollableFrame(self)
        self._main_frame.pack(fill="both", expand=True, padx=10, pady=10)

        # Connection section
        self._create_connection_section()

        # Follow car section
        self._create_follow_car_section()

        # Camera groups section
        self._create_camera_groups_section()

        # Controls section
        self._create_controls_section()

        # Presets section
        self._create_presets_section()

        # Hotkeys section
        self._create_hotkeys_section()

    def _create_connection_section(self):
        """Create the connection management section"""
        frame = ctk.CTkFrame(self._main_frame)
        frame.pack(fill="x", pady=(0, 10))

        label = ctk.CTkLabel(frame, text="Connection", font=ctk.CTkFont(weight="bold"))
        label.pack(anchor="w", padx=10, pady=(10, 5))

        # Status row
        status_frame = ctk.CTkFrame(frame, fg_color="transparent")
        status_frame.pack(fill="x", padx=10)

        self._status_indicator = ctk.CTkLabel(
            status_frame, text="\u25cf", text_color="red", font=ctk.CTkFont(size=16)
        )
        self._status_indicator.pack(side="left")

        self._status_label = ctk.CTkLabel(status_frame, text="Disconnected")
        self._status_label.pack(side="left", padx=(5, 20))

        self._track_label = ctk.CTkLabel(status_frame, text="", text_color="gray")
        self._track_label.pack(side="left")

        # Buttons row
        btn_frame = ctk.CTkFrame(frame, fg_color="transparent")
        btn_frame.pack(fill="x", padx=10, pady=(10, 10))

        self._connect_btn = ctk.CTkButton(
            btn_frame, text="Connect", width=100, command=self._connect
        )
        self._connect_btn.pack(side="left", padx=(0, 5))

        self._disconnect_btn = ctk.CTkButton(
            btn_frame,
            text="Disconnect",
            width=100,
            command=self._disconnect,
            state="disabled",
        )
        self._disconnect_btn.pack(side="left", padx=(0, 20))

        self._auto_reconnect_cb = ctk.CTkCheckBox(
            btn_frame, text="Auto-reconnect", variable=self._auto_reconnect
        )
        self._auto_reconnect_cb.pack(side="left")

    def _create_follow_car_section(self):
        """Create the car following section"""
        frame = ctk.CTkFrame(self._main_frame)
        frame.pack(fill="x", pady=(0, 10))

        label = ctk.CTkLabel(frame, text="Follow Car", font=ctk.CTkFont(weight="bold"))
        label.pack(anchor="w", padx=10, pady=(10, 5))

        # Driver selection row
        select_frame = ctk.CTkFrame(frame, fg_color="transparent")
        select_frame.pack(fill="x", padx=10)

        self._driver_var = ctk.StringVar(value="")
        self._driver_dropdown = ctk.CTkComboBox(
            select_frame,
            variable=self._driver_var,
            values=["(No drivers)"],
            width=400,
            state="readonly",
        )
        self._driver_dropdown.pack(side="left", padx=(0, 10))

        self._follow_btn = ctk.CTkButton(
            select_frame, text="Follow", width=80, command=self._follow_car
        )
        self._follow_btn.pack(side="left")

        self._refresh_drivers_btn = ctk.CTkButton(
            select_frame, text="\u21bb", width=40, command=self._refresh_drivers
        )
        self._refresh_drivers_btn.pack(side="left", padx=(5, 0))

        # Currently following
        self._following_label = ctk.CTkLabel(
            frame, text="Currently Following: None", text_color="gray"
        )
        self._following_label.pack(anchor="w", padx=10, pady=(5, 10))

    def _create_camera_groups_section(self):
        """Create the camera groups configuration section"""
        frame = ctk.CTkFrame(self._main_frame)
        frame.pack(fill="x", pady=(0, 10))

        label = ctk.CTkLabel(
            frame, text="Camera Groups", font=ctk.CTkFont(weight="bold")
        )
        label.pack(anchor="w", padx=10, pady=(10, 5))

        # Two-column layout for groups
        groups_frame = ctk.CTkFrame(frame, fg_color="transparent")
        groups_frame.pack(fill="x", padx=10)
        groups_frame.grid_columnconfigure(0, weight=1)
        groups_frame.grid_columnconfigure(1, weight=1)

        # Primary group
        primary_frame = ctk.CTkFrame(groups_frame)
        primary_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 5))

        ctk.CTkLabel(
            primary_frame, text="PRIMARY", font=ctk.CTkFont(weight="bold")
        ).pack(pady=(10, 5))

        self._primary_camera_frame = ctk.CTkScrollableFrame(primary_frame, height=120)
        self._primary_camera_frame.pack(fill="x", padx=10, pady=5)

        self._primary_checkboxes: dict[str, ctk.CTkCheckBox] = {}

        # Primary settings
        primary_settings = ctk.CTkFrame(primary_frame, fg_color="transparent")
        primary_settings.pack(fill="x", padx=10, pady=5)

        ctk.CTkLabel(primary_settings, text="Interval:").pack(side="left")
        self._primary_interval_var = ctk.StringVar(value="20")
        self._primary_interval = ctk.CTkEntry(
            primary_settings, textvariable=self._primary_interval_var, width=50
        )
        self._primary_interval.pack(side="left", padx=(5, 0))
        ctk.CTkLabel(primary_settings, text="sec").pack(side="left", padx=(5, 20))

        ctk.CTkLabel(primary_settings, text="Mode:").pack(side="left")
        self._primary_mode_var = ctk.StringVar(value="sequential")
        self._primary_mode = ctk.CTkComboBox(
            primary_settings,
            variable=self._primary_mode_var,
            values=["sequential", "random"],
            width=100,
            state="readonly",
        )
        self._primary_mode.pack(side="left", padx=(5, 0))

        # Occasional group
        occasional_frame = ctk.CTkFrame(groups_frame)
        occasional_frame.grid(row=0, column=1, sticky="nsew", padx=(5, 0))

        ctk.CTkLabel(
            occasional_frame, text="OCCASIONAL", font=ctk.CTkFont(weight="bold")
        ).pack(pady=(10, 5))

        self._occasional_camera_frame = ctk.CTkScrollableFrame(
            occasional_frame, height=120
        )
        self._occasional_camera_frame.pack(fill="x", padx=10, pady=5)

        self._occasional_checkboxes: dict[str, ctk.CTkCheckBox] = {}

        # Occasional settings
        occasional_settings = ctk.CTkFrame(occasional_frame, fg_color="transparent")
        occasional_settings.pack(fill="x", padx=10, pady=5)

        ctk.CTkLabel(occasional_settings, text="Interval:").pack(side="left")
        self._occasional_interval_var = ctk.StringVar(value="60")
        self._occasional_interval = ctk.CTkEntry(
            occasional_settings, textvariable=self._occasional_interval_var, width=50
        )
        self._occasional_interval.pack(side="left", padx=(5, 0))
        ctk.CTkLabel(occasional_settings, text="sec").pack(side="left", padx=(5, 20))

        ctk.CTkLabel(occasional_settings, text="Mode:").pack(side="left")
        self._occasional_mode_var = ctk.StringVar(value="random")
        self._occasional_mode = ctk.CTkComboBox(
            occasional_settings,
            variable=self._occasional_mode_var,
            values=["sequential", "random"],
            width=100,
            state="readonly",
        )
        self._occasional_mode.pack(side="left", padx=(5, 0))

        # Pattern configuration
        pattern_frame = ctk.CTkFrame(frame, fg_color="transparent")
        pattern_frame.pack(fill="x", padx=10, pady=(10, 10))

        ctk.CTkLabel(pattern_frame, text="Pattern: Show Primary").pack(side="left")
        self._pattern_cycles_var = ctk.StringVar(value="5")
        self._pattern_cycles = ctk.CTkEntry(
            pattern_frame, textvariable=self._pattern_cycles_var, width=50
        )
        self._pattern_cycles.pack(side="left", padx=5)
        ctk.CTkLabel(pattern_frame, text="times, then Occasional 1 time").pack(
            side="left"
        )

        # Refresh cameras button
        self._refresh_cameras_btn = ctk.CTkButton(
            frame, text="Refresh Cameras", width=120, command=self._refresh_cameras
        )
        self._refresh_cameras_btn.pack(pady=(0, 10))

    def _create_controls_section(self):
        """Create the cycling controls section"""
        frame = ctk.CTkFrame(self._main_frame)
        frame.pack(fill="x", pady=(0, 10))

        label = ctk.CTkLabel(frame, text="Controls", font=ctk.CTkFont(weight="bold"))
        label.pack(anchor="w", padx=10, pady=(10, 5))

        # Main control row
        control_frame = ctk.CTkFrame(frame, fg_color="transparent")
        control_frame.pack(fill="x", padx=10, pady=5)

        # Start/Stop button
        self._start_stop_btn = ctk.CTkButton(
            control_frame,
            text="\u25b6 START CYCLING",
            width=200,
            height=50,
            font=ctk.CTkFont(size=16, weight="bold"),
            command=self._toggle_cycling,
        )
        self._start_stop_btn.pack(side="left", padx=(0, 20))

        # Status display
        status_display = ctk.CTkFrame(control_frame, fg_color="transparent")
        status_display.pack(side="left", fill="x", expand=True)

        self._current_camera_label = ctk.CTkLabel(
            status_display, text="Current: --", font=ctk.CTkFont(size=14)
        )
        self._current_camera_label.pack(anchor="w")

        self._next_in_label = ctk.CTkLabel(
            status_display, text="Next in: --", text_color="gray"
        )
        self._next_in_label.pack(anchor="w")

        # Secondary controls
        secondary_frame = ctk.CTkFrame(frame, fg_color="transparent")
        secondary_frame.pack(fill="x", padx=10, pady=(5, 10))

        self._next_btn = ctk.CTkButton(
            secondary_frame, text="Next Camera", width=120, command=self._next_camera
        )
        self._next_btn.pack(side="left", padx=(0, 10))

        self._pause_btn = ctk.CTkButton(
            secondary_frame, text="Pause", width=80, command=self._toggle_pause
        )
        self._pause_btn.pack(side="left")

    def _create_presets_section(self):
        """Create the presets management section"""
        frame = ctk.CTkFrame(self._main_frame)
        frame.pack(fill="x", pady=(0, 10))

        label = ctk.CTkLabel(frame, text="Presets", font=ctk.CTkFont(weight="bold"))
        label.pack(anchor="w", padx=10, pady=(10, 5))

        preset_frame = ctk.CTkFrame(frame, fg_color="transparent")
        preset_frame.pack(fill="x", padx=10, pady=(0, 10))

        self._preset_var = ctk.StringVar(value="")
        self._preset_dropdown = ctk.CTkComboBox(
            preset_frame,
            variable=self._preset_var,
            values=list_presets() or ["(No presets)"],
            width=250,
        )
        self._preset_dropdown.pack(side="left", padx=(0, 10))

        self._load_preset_btn = ctk.CTkButton(
            preset_frame, text="Load", width=60, command=self._load_preset
        )
        self._load_preset_btn.pack(side="left", padx=(0, 5))

        self._save_preset_btn = ctk.CTkButton(
            preset_frame, text="Save", width=60, command=self._save_preset
        )
        self._save_preset_btn.pack(side="left", padx=(0, 5))

        self._delete_preset_btn = ctk.CTkButton(
            preset_frame, text="Delete", width=60, command=self._delete_preset
        )
        self._delete_preset_btn.pack(side="left")

    def _create_hotkeys_section(self):
        """Create the optional hotkeys configuration section"""
        frame = ctk.CTkFrame(self._main_frame)
        frame.pack(fill="x", pady=(0, 10))

        label = ctk.CTkLabel(
            frame, text="Global Hotkeys (Optional)", font=ctk.CTkFont(weight="bold")
        )
        label.pack(anchor="w", padx=10, pady=(10, 5))

        # Enable checkbox
        self._hotkeys_enabled_var = ctk.BooleanVar(value=False)
        self._hotkeys_enabled_cb = ctk.CTkCheckBox(
            frame,
            text="Enable Global Hotkeys",
            variable=self._hotkeys_enabled_var,
            command=self._toggle_hotkeys,
        )
        self._hotkeys_enabled_cb.pack(anchor="w", padx=10, pady=5)

        # Hotkey entries
        hotkey_frame = ctk.CTkFrame(frame, fg_color="transparent")
        hotkey_frame.pack(fill="x", padx=10, pady=(0, 10))

        # Start/Stop
        ctk.CTkLabel(hotkey_frame, text="Start/Stop:").grid(
            row=0, column=0, sticky="e", padx=(0, 5), pady=2
        )
        self._hotkey_start_stop_var = ctk.StringVar(value="ctrl+shift+f1")
        self._hotkey_start_stop = ctk.CTkEntry(
            hotkey_frame, textvariable=self._hotkey_start_stop_var, width=150
        )
        self._hotkey_start_stop.grid(row=0, column=1, padx=(0, 20), pady=2)

        # Next
        ctk.CTkLabel(hotkey_frame, text="Next:").grid(
            row=0, column=2, sticky="e", padx=(0, 5), pady=2
        )
        self._hotkey_next_var = ctk.StringVar(value="ctrl+shift+f2")
        self._hotkey_next = ctk.CTkEntry(
            hotkey_frame, textvariable=self._hotkey_next_var, width=150
        )
        self._hotkey_next.grid(row=0, column=3, pady=2)

        # Pause
        ctk.CTkLabel(hotkey_frame, text="Pause:").grid(
            row=1, column=0, sticky="e", padx=(0, 5), pady=2
        )
        self._hotkey_pause_var = ctk.StringVar(value="ctrl+shift+f3")
        self._hotkey_pause = ctk.CTkEntry(
            hotkey_frame, textvariable=self._hotkey_pause_var, width=150
        )
        self._hotkey_pause.grid(row=1, column=1, padx=(0, 20), pady=2)

        if not self._hotkey_manager.is_available():
            note = ctk.CTkLabel(
                frame,
                text="Note: keyboard library not installed. Hotkeys unavailable.",
                text_color="orange",
            )
            note.pack(anchor="w", padx=10, pady=(0, 10))

    # -------------------------------------------------------------------------
    # Connection Methods
    # -------------------------------------------------------------------------

    def _connect(self):
        """Connect to iRacing"""
        if self._client.connect():
            self._state.connected = True
            self._update_connection_ui(True)
            self._refresh_session_info()
            self._refresh_cameras()
            self._refresh_drivers()
        else:
            messagebox.showwarning(
                "Connection Failed",
                "Could not connect to iRacing. Make sure iRacing is running.",
            )

    def _disconnect(self):
        """Disconnect from iRacing"""
        if self._cycler and self._cycler.is_running():
            self._cycler.stop()

        self._client.disconnect()
        self._state.connected = False
        self._update_connection_ui(False)

    def _update_connection_ui(self, connected: bool):
        """Update UI elements based on connection state"""
        if connected:
            self._status_indicator.configure(text_color="green")
            self._status_label.configure(text="Connected")
            self._connect_btn.configure(state="disabled")
            self._disconnect_btn.configure(state="normal")
        else:
            self._status_indicator.configure(text_color="red")
            self._status_label.configure(text="Disconnected")
            self._track_label.configure(text="")
            self._connect_btn.configure(state="normal")
            self._disconnect_btn.configure(state="disabled")

    def _refresh_session_info(self):
        """Refresh session information display"""
        info = self._client.get_session_info()
        track = info.get("track_name", "")
        session_type = info.get("session_type", "")

        self._state.current_track = track
        self._state.session_type = session_type

        display = track
        if session_type:
            display += f" - {session_type}"
        self._track_label.configure(text=display)

    # -------------------------------------------------------------------------
    # Driver/Car Methods
    # -------------------------------------------------------------------------

    def _refresh_drivers(self):
        """Refresh the driver list"""
        drivers = self._client.get_drivers()
        self._state.drivers = drivers

        if drivers:
            values = [d.display_name for d in drivers]
            self._driver_dropdown.configure(values=values)
            if values:
                self._driver_var.set(values[0])
        else:
            self._driver_dropdown.configure(values=["(No drivers)"])
            self._driver_var.set("(No drivers)")

    def _follow_car(self):
        """Follow the selected car"""
        if not self._state.connected:
            return

        selected = self._driver_var.get()
        if selected == "(No drivers)":
            return

        # Find the driver
        for driver in self._state.drivers:
            if driver.display_name == selected:
                self._client.follow_car(driver.car_number_raw)
                self._state.followed_car_idx = driver.car_idx
                self._state.followed_car_number = driver.car_number
                self._following_label.configure(
                    text=f"Currently Following: #{driver.car_number} - {driver.name}"
                )
                break

    # -------------------------------------------------------------------------
    # Camera Methods
    # -------------------------------------------------------------------------

    def _refresh_cameras(self):
        """Refresh the camera list and checkboxes"""
        cameras = self._client.get_cameras()
        self._state.available_cameras = cameras

        # Clear existing checkboxes
        for widget in self._primary_camera_frame.winfo_children():
            widget.destroy()
        for widget in self._occasional_camera_frame.winfo_children():
            widget.destroy()

        self._primary_checkboxes.clear()
        self._occasional_checkboxes.clear()

        # Create checkboxes for each camera
        for name in sorted(cameras.keys()):
            # Primary checkbox
            primary_var = ctk.BooleanVar(value=name in self._primary_group.cameras)
            primary_cb = ctk.CTkCheckBox(
                self._primary_camera_frame,
                text=name,
                variable=primary_var,
                command=lambda n=name, v=primary_var: self._on_primary_camera_toggle(
                    n, v
                ),
            )
            primary_cb.pack(anchor="w")
            self._primary_checkboxes[name] = primary_cb

            # Occasional checkbox
            occasional_var = ctk.BooleanVar(
                value=name in self._occasional_group.cameras
            )
            occasional_cb = ctk.CTkCheckBox(
                self._occasional_camera_frame,
                text=name,
                variable=occasional_var,
                command=lambda n=name, v=occasional_var: self._on_occasional_camera_toggle(
                    n, v
                ),
            )
            occasional_cb.pack(anchor="w")
            self._occasional_checkboxes[name] = occasional_cb

    def _on_primary_camera_toggle(self, name: str, var: ctk.BooleanVar):
        """Handle primary camera checkbox toggle"""
        if var.get():
            if name not in self._primary_group.cameras:
                self._primary_group.cameras.append(name)
        else:
            if name in self._primary_group.cameras:
                self._primary_group.cameras.remove(name)
        self._update_cycler_config()

    def _on_occasional_camera_toggle(self, name: str, var: ctk.BooleanVar):
        """Handle occasional camera checkbox toggle"""
        if var.get():
            if name not in self._occasional_group.cameras:
                self._occasional_group.cameras.append(name)
        else:
            if name in self._occasional_group.cameras:
                self._occasional_group.cameras.remove(name)
        self._update_cycler_config()

    # -------------------------------------------------------------------------
    # Cycling Control Methods
    # -------------------------------------------------------------------------

    def _toggle_cycling(self):
        """Start or stop camera cycling"""
        if self._cycler and self._cycler.is_running():
            self._stop_cycling()
        else:
            self._start_cycling()

    def _start_cycling(self):
        """Start camera cycling"""
        if not self._state.connected:
            messagebox.showwarning("Not Connected", "Please connect to iRacing first.")
            return

        self._read_config_from_ui()

        if not self._primary_group.cameras:
            messagebox.showwarning(
                "No Cameras", "Please select at least one primary camera."
            )
            return

        self._cycler = CameraCycler(
            client=self._client,
            primary_group=self._primary_group,
            occasional_group=self._occasional_group,
            pattern=self._pattern,
            on_camera_change=self._on_camera_change,
        )

        if self._cycler.start():
            self._state.cycling_active = True
            self._start_stop_btn.configure(
                text="\u25a0 STOP CYCLING", fg_color="red", hover_color="darkred"
            )
        else:
            messagebox.showerror("Error", "Failed to start cycling.")

    def _stop_cycling(self):
        """Stop camera cycling"""
        if self._cycler:
            self._cycler.stop()
            self._cycler = None

        self._state.cycling_active = False
        self._state.cycling_paused = False
        self._start_stop_btn.configure(
            text="\u25b6 START CYCLING", fg_color=["#3B8ED0", "#1F6AA5"], hover_color=["#36719F", "#144870"]
        )
        self._pause_btn.configure(text="Pause")
        self._current_camera_label.configure(text="Current: --")
        self._next_in_label.configure(text="Next in: --")

    def _toggle_pause(self):
        """Toggle pause state"""
        if not self._cycler or not self._cycler.is_running():
            return

        if self._cycler.is_paused():
            self._cycler.resume()
            self._state.cycling_paused = False
            self._pause_btn.configure(text="Pause")
        else:
            self._cycler.pause()
            self._state.cycling_paused = True
            self._pause_btn.configure(text="Resume")

    def _next_camera(self):
        """Skip to the next camera"""
        if self._cycler and self._cycler.is_running():
            self._cycler.next_camera()

    def _on_camera_change(self, camera_name: str, group: str):
        """Callback when camera changes"""
        self._state.current_camera = camera_name
        self._state.current_group = group

    def _update_cycler_config(self):
        """Update the cycler with current configuration"""
        if self._cycler and self._cycler.is_running():
            self._read_config_from_ui()
            self._cycler.update_config(
                self._primary_group, self._occasional_group, self._pattern
            )

    def _read_config_from_ui(self):
        """Read current configuration from UI widgets"""
        # Primary group
        try:
            self._primary_group.interval = int(self._primary_interval_var.get())
        except ValueError:
            self._primary_group.interval = 20

        self._primary_group.mode = CycleMode(self._primary_mode_var.get())

        # Occasional group
        try:
            self._occasional_group.interval = int(self._occasional_interval_var.get())
        except ValueError:
            self._occasional_group.interval = 60

        self._occasional_group.mode = CycleMode(self._occasional_mode_var.get())

        # Pattern
        try:
            self._pattern.primary_cycles_before_occasional = int(
                self._pattern_cycles_var.get()
            )
        except ValueError:
            self._pattern.primary_cycles_before_occasional = 5

    # -------------------------------------------------------------------------
    # Preset Methods
    # -------------------------------------------------------------------------

    def _load_preset(self):
        """Load selected preset"""
        name = self._preset_var.get()
        if not name or name == "(No presets)":
            return

        preset = load_preset(name)
        if not preset:
            messagebox.showerror("Error", f"Failed to load preset: {name}")
            return

        # Apply to UI
        self._primary_group = preset.primary_group
        self._occasional_group = preset.occasional_group
        self._pattern = preset.pattern
        self._hotkey_config = preset.hotkeys

        # Update UI widgets
        self._primary_interval_var.set(str(self._primary_group.interval))
        self._primary_mode_var.set(self._primary_group.mode.value)
        self._occasional_interval_var.set(str(self._occasional_group.interval))
        self._occasional_mode_var.set(self._occasional_group.mode.value)
        self._pattern_cycles_var.set(str(self._pattern.primary_cycles_before_occasional))

        # Update hotkey UI
        self._hotkeys_enabled_var.set(self._hotkey_config.enabled)
        self._hotkey_start_stop_var.set(self._hotkey_config.start_stop)
        self._hotkey_next_var.set(self._hotkey_config.next_camera)
        self._hotkey_pause_var.set(self._hotkey_config.pause_toggle)

        # Update camera checkboxes
        self._refresh_cameras()

        # Update cycler if running
        self._update_cycler_config()

    def _save_preset(self):
        """Save current configuration as preset"""
        name = self._preset_var.get()
        if not name or name == "(No presets)":
            # Ask for name
            dialog = ctk.CTkInputDialog(
                text="Enter preset name:", title="Save Preset"
            )
            name = dialog.get_input()
            if not name:
                return

        self._read_config_from_ui()

        preset = Preset(
            name=name,
            created=datetime.now().isoformat(),
            primary_group=self._primary_group,
            occasional_group=self._occasional_group,
            pattern=self._pattern,
            last_followed_car=self._state.followed_car_number,
            hotkeys=HotkeyConfig(
                enabled=self._hotkeys_enabled_var.get(),
                start_stop=self._hotkey_start_stop_var.get(),
                next_camera=self._hotkey_next_var.get(),
                pause_toggle=self._hotkey_pause_var.get(),
            ),
        )

        if save_preset(preset):
            # Refresh dropdown
            self._preset_dropdown.configure(values=list_presets())
            self._preset_var.set(name)
            messagebox.showinfo("Saved", f"Preset '{name}' saved successfully.")
        else:
            messagebox.showerror("Error", "Failed to save preset.")

    def _delete_preset(self):
        """Delete selected preset"""
        name = self._preset_var.get()
        if not name or name == "(No presets)":
            return

        if messagebox.askyesno("Confirm Delete", f"Delete preset '{name}'?"):
            if delete_preset(name):
                presets = list_presets()
                self._preset_dropdown.configure(values=presets or ["(No presets)"])
                self._preset_var.set(presets[0] if presets else "(No presets)")
            else:
                messagebox.showerror("Error", "Failed to delete preset.")

    # -------------------------------------------------------------------------
    # Hotkey Methods
    # -------------------------------------------------------------------------

    def _toggle_hotkeys(self):
        """Toggle global hotkeys on/off"""
        if self._hotkeys_enabled_var.get():
            config = HotkeyConfig(
                enabled=True,
                start_stop=self._hotkey_start_stop_var.get(),
                next_camera=self._hotkey_next_var.get(),
                pause_toggle=self._hotkey_pause_var.get(),
            )
            if not self._hotkey_manager.enable(config):
                self._hotkeys_enabled_var.set(False)
                messagebox.showwarning(
                    "Hotkeys", "Failed to enable hotkeys. Check keyboard library."
                )
        else:
            self._hotkey_manager.disable()

    # -------------------------------------------------------------------------
    # Update Loop
    # -------------------------------------------------------------------------

    def _schedule_update(self):
        """Schedule the next UI update"""
        self._update()
        self.after(UPDATE_INTERVAL_MS, self._schedule_update)

    def _update(self):
        """Periodic update for UI state"""
        # Check connection status
        if self._state.connected and not self._client.is_connected():
            self._state.connected = False
            self._update_connection_ui(False)

            if self._auto_reconnect.get():
                self._connect()

        # Update cycling display
        if self._cycler and self._cycler.is_running():
            camera = self._cycler.get_current_camera()
            group = self._cycler.get_current_group()
            time_until = self._cycler.get_time_until_next()

            self._current_camera_label.configure(
                text=f"Current: {camera} ({group})"
            )

            if self._cycler.is_paused():
                self._next_in_label.configure(text="Next in: PAUSED")
            else:
                self._next_in_label.configure(text=f"Next in: {time_until}s")

    # -------------------------------------------------------------------------
    # Cleanup
    # -------------------------------------------------------------------------

    def _on_close(self):
        """Handle window close"""
        if self._cycler:
            self._cycler.stop()

        self._hotkey_manager.disable()
        self._client.disconnect()
        self.destroy()
