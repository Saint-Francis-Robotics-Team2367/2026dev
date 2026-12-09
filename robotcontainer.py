"""Wires the robot together: subsystems, default commands, and button bindings.

Kept separate from ``robot.py`` (the standard command-based pattern) so the robot
lifecycle and the wiring can evolve independently.
"""

import commands2

from commands.align import AlignToTag
from commands.auto import demo_auto
from commands.drive import DriveByController
from fether import CommandFetherController
from subsystems.drivetrain import Drivetrain
from subsystems.questnav_subsystem import QuestNavSubsystem


class RobotContainer:
    """Declarative container for subsystems and operator controls."""

    def __init__(self) -> None:
        self.drivetrain = Drivetrain()
        # Registered after the drivetrain, so each loop odometry updates first and
        # QuestNav frames are fused into the fresh estimate.
        self.questnav = QuestNavSubsystem(self.drivetrain)
        # Driver input comes from the Fether iPhone app over NetworkTables. It reads
        # zero/False when the phone is stale (>250 ms), so a lost phone stops the
        # robot. The Driver Station still does the enabling.
        self.driver_controller = CommandFetherController()
        # The Pi 5 SystemCore image has no battery sensing: the HAL warns, with a
        # stack trace, on every read. Don't publish a voltage to the phone.
        self.driver_controller.set_battery_voltage_supplier(None)

        # Teleop default: drive field-relative from the driver's sticks.
        self.drivetrain.set_default_command(
            DriveByController(self.drivetrain, self.driver_controller)
        )
        self.configure_bindings()

    def configure_bindings(self) -> None:
        """Bind operator controls to commands."""
        # Hold phone button 1 (A): drive to 1 m in front of the target AprilTag and hold there.
        # Release to get the sticks back (the default command resumes).
        self.align_command = AlignToTag(
            self.drivetrain, self.questnav, self.driver_controller
        )
        self.driver_controller.button(1).while_true(self.align_command)

    def get_autonomous_command(self) -> commands2.Command:
        """The routine that runs in Autonomous (scheduled by robot.py)."""
        return demo_auto(self.drivetrain)
