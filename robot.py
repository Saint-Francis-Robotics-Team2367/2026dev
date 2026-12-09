"""2027 FRC robot — command-based entry point.

Run in the WPILib Simulation GUI with:  robotpy sim
Run the headless smoke tests with:      robotpy test
"""

import commands2
import hal
import wpilib

from commands.debug import SpinAllMotors
from dslog import log
from robotcontainer import RobotContainer


class MyRobot(commands2.TimedCommandRobot):
    """Main robot class.

    ``TimedCommandRobot`` runs the ``CommandScheduler`` every periodic loop for
    us, so all we do here is build the ``RobotContainer`` that wires up the
    subsystems, default commands, and button bindings, then schedule the
    autonomous command when Autonomous starts.

    Note: 2027 removed ``robotInit`` — setup happens in the constructor.
    """

    def __init__(self) -> None:
        super().__init__()
        self.container = RobotContainer()
        self._auto_command: commands2.Command | None = None
        self._spin_command: commands2.Command | None = None
        self._last_ds_state: tuple | None = None
        self._last_blocker: str | None = None
        self._blocker_check = wpilib.Timer()
        self._blocker_check.start()
        log("[robot] code started")

    def robot_periodic(self) -> None:
        # Log every DS state change so a mode that never starts is visible.
        state = (
            wpilib.DriverStationBackend.is_ds_attached(),
            wpilib.DriverStationBackend.is_enabled(),
            wpilib.DriverStationBackend.get_robot_mode(),
            wpilib.DriverStationBackend.get_opmode(),
        )
        if state != self._last_ds_state:
            self._last_ds_state = state
            attached, enabled, mode, opmode = state
            line = (
                f"[robot] DS attached={attached} enabled={enabled} "
                f"mode={mode} opmode={opmode!r}"
            )
            log(line)
            self.container.driver_controller.log_info(line)

        if self._blocker_check.advance_if_elapsed(1.0):
            self._report_drive_blocker()

    def _report_drive_blocker(self) -> None:
        """Say, on the phone's Log tab and the console, why teleop can't drive.

        Phoenix only drives while a Driver Station has enabled the robot. That is
        the Fether app itself with "Act as Driver Station" on (the default), or the
        official Driver Station. The phone also gates the sticks. Logged on change.
        """
        phone = self.container.driver_controller
        missing = self.container.drivetrain.missing_devices()
        if not wpilib.DriverStationBackend.is_ds_attached():
            blocker = (
                "no Driver Station: turn on Act as Driver Station in Fether, "
                "or connect the official one"
            )
        elif not wpilib.DriverStationBackend.is_enabled():
            blocker = "robot disabled: Enable on the phone (or the Driver Station)"
        elif wpilib.DriverStationBackend.get_robot_mode() != hal.RobotMode.TELEOPERATED:
            blocker = (
                "not in Teleop: pick Teleop on the phone (sticks only drive in Teleop)"
            )
        elif not phone.is_connected():
            blocker = "phone not connected (or silent for 250 ms)"
        elif not phone.is_enabled():
            blocker = "phone disabled: enable it on the phone"
        elif missing:
            blocker = (
                f"{len(missing)} CAN device(s) not answering: {', '.join(missing)}. "
                "Is can_s0 switched to classic?"
            )
        else:
            blocker = ""
        if blocker != self._last_blocker:
            self._last_blocker = blocker
            text = f"[drive] {blocker}" if blocker else "[drive] ready: sticks drive"
            log(text)
            if blocker:
                phone.log_warn(text)
            else:
                phone.log_info(text)

    def driver_station_connected(self) -> None:
        log("[robot] driver station connected")

    def autonomous_init(self) -> None:
        log("[robot] autonomous")
        self._auto_command = self.container.get_autonomous_command()
        self._auto_command.schedule()

    def teleop_init(self) -> None:
        log("[robot] teleop")
        # Stop the autonomous routine so it doesn't fight the teleop drive command.
        if self._auto_command is not None:
            self._auto_command.cancel()

    def disabled_init(self) -> None:
        log("[robot] disabled")

    def utility_init(self) -> None:
        # Bring-up: spin each motor in turn, no joystick; watch the Driver Station console.
        log("[robot] utility mode: spinning all drive/steer motors")
        self._spin_command = SpinAllMotors(self.container.drivetrain)
        self._spin_command.schedule()

    def utility_exit(self) -> None:
        if self._spin_command is not None:
            self._spin_command.cancel()
