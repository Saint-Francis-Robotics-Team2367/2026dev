"""robot.py says why teleop can't drive, on the phone's log and the console."""

import commands2
import hal
from wpilib.simulation import DriverStationSim

from robot import MyRobot


def _blocker(robot: MyRobot) -> str | None:
    DriverStationSim.notify_new_data()
    robot._report_drive_blocker()
    return robot._last_blocker


def test_reports_each_missing_enable_in_order() -> None:
    robot = MyRobot()
    try:
        DriverStationSim.set_ds_attached(True)
        DriverStationSim.set_enabled(False)
        assert "robot disabled" in (_blocker(robot) or "")

        DriverStationSim.set_enabled(True)
        DriverStationSim.set_robot_mode(hal.RobotMode.AUTONOMOUS)
        assert "not in Teleop" in (_blocker(robot) or "")

        DriverStationSim.set_robot_mode(hal.RobotMode.TELEOPERATED)
        assert "phone not connected" in (_blocker(robot) or "")
    finally:
        DriverStationSim.set_enabled(False)
        DriverStationSim.notify_new_data()
        robot.container.driver_controller.close()
        scheduler = commands2.CommandScheduler.get_instance()
        scheduler.cancel_all()
        scheduler.unregister_all_subsystems()
        scheduler.get_active_button_loop().clear()
