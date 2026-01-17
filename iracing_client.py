"""
iRacing SDK wrapper for Camera Director
"""

from typing import Optional
import irsdk

from models import Driver


class iRacingClient:
    """Wrapper around pyirsdk for camera and session management"""

    def __init__(self):
        self._ir = irsdk.IRSDK()
        self._connected = False

    def connect(self) -> bool:
        """Attempt to connect to iRacing"""
        if self._ir.startup():
            self._connected = True
            return True
        return False

    def disconnect(self) -> None:
        """Disconnect from iRacing"""
        self._ir.shutdown()
        self._connected = False

    def is_connected(self) -> bool:
        """Check if currently connected to iRacing"""
        if self._connected and not self._ir.is_connected:
            self._connected = False
        return self._connected

    def get_session_info(self) -> dict:
        """Get current session information"""
        if not self.is_connected():
            return {}

        info = {}

        # Get track name
        weekend_info = self._ir["WeekendInfo"]
        if weekend_info:
            info["track_name"] = weekend_info.get("TrackDisplayName", "Unknown Track")
            info["track_config"] = weekend_info.get("TrackConfigName", "")

        # Get session type
        session_info = self._ir["SessionInfo"]
        if session_info and "Sessions" in session_info:
            sessions = session_info["Sessions"]
            session_num = self._ir["SessionNum"]
            if session_num is not None and 0 <= session_num < len(sessions):
                info["session_type"] = sessions[session_num].get("SessionType", "Unknown")

        return info

    def get_drivers(self) -> list[Driver]:
        """Get list of all drivers in the session"""
        if not self.is_connected():
            return []

        drivers = []
        driver_info = self._ir["DriverInfo"]

        if driver_info and "Drivers" in driver_info:
            for d in driver_info["Drivers"]:
                # Skip pace car and invalid entries
                if d.get("CarIsPaceCar", 0) == 1:
                    continue
                if d.get("UserName", "") == "Pace Car":
                    continue

                car_idx = d.get("CarIdx", -1)
                if car_idx < 0:
                    continue

                driver = Driver(
                    car_idx=car_idx,
                    car_number=str(d.get("CarNumber", "?")),
                    car_number_raw=d.get("CarNumberRaw", 0),
                    name=d.get("UserName", "Unknown Driver"),
                    team=d.get("TeamName", ""),
                )
                drivers.append(driver)

        # Sort by car number
        drivers.sort(key=lambda d: d.car_number_raw)
        return drivers

    def get_cameras(self) -> dict[str, int]:
        """Get all available camera groups: {name: id}"""
        if not self.is_connected():
            return {}

        cameras = {}
        camera_info = self._ir["CameraInfo"]

        if camera_info and "Groups" in camera_info:
            for group in camera_info["Groups"]:
                name = group.get("GroupName", "")
                group_id = group.get("GroupNum", -1)
                if name and group_id >= 0:
                    cameras[name] = group_id

        return cameras

    def get_followed_car(self) -> Optional[int]:
        """Get the car index currently being followed"""
        if not self.is_connected():
            return None
        return self._ir["CamCarIdx"]

    def follow_car(self, car_number_raw: int) -> None:
        """Set camera to follow a specific car by raw car number"""
        if not self.is_connected():
            return

        # Get current camera group
        current_group = self._ir["CamGroupNumber"]
        if current_group is None:
            current_group = 1  # Default to first camera group

        # Switch to the car while keeping current camera
        self._ir.cam_switch_num(car_number_raw, current_group, 0)

    def switch_camera(self, car_number_raw: int, camera_id: int) -> None:
        """Switch to a specific camera for a specific car"""
        if not self.is_connected():
            return
        self._ir.cam_switch_num(car_number_raw, camera_id, 0)

    def switch_camera_current_car(self, camera_id: int) -> None:
        """Switch camera while keeping focus on current car"""
        if not self.is_connected():
            return

        # Get currently focused car
        car_idx = self._ir["CamCarIdx"]
        if car_idx is None:
            # No car focused, just switch camera position
            self._ir.cam_switch_pos(0, camera_id, 0)
            return

        # Find the car's raw number
        driver_info = self._ir["DriverInfo"]
        if driver_info and "Drivers" in driver_info:
            for d in driver_info["Drivers"]:
                if d.get("CarIdx") == car_idx:
                    car_number_raw = d.get("CarNumberRaw", 0)
                    self._ir.cam_switch_num(car_number_raw, camera_id, 0)
                    return

        # Fallback
        self._ir.cam_switch_pos(0, camera_id, 0)

    def get_current_camera_group(self) -> Optional[int]:
        """Get the current camera group ID"""
        if not self.is_connected():
            return None
        return self._ir["CamGroupNumber"]

    def get_camera_name_by_id(self, camera_id: int) -> str:
        """Get camera name from its ID"""
        cameras = self.get_cameras()
        for name, cid in cameras.items():
            if cid == camera_id:
                return name
        return "Unknown"
