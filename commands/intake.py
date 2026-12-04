"""Basic intake commands: start, set speed, or stop."""

from commands2 import Command

from subsystems.intake import Intake


class StartIntake(Command):
    """Runs the intake at full speed until cancelled; stops when it ends."""

    def __init__(self, intake: Intake) -> None:
        super().__init__()
        self._intake = intake
        self.add_requirements(intake)

    def initialize(self) -> None:
        self._intake.start()

    def execute(self) -> None:
        self._intake.start()

    def end(self, interrupted: bool) -> None:
        self._intake.stop()


class SetIntakeSpeed(Command):
    """Runs the intake at a fixed speed (``-1``..``1``) until cancelled."""

    def __init__(self, intake: Intake, speed: float) -> None:
        super().__init__()
        self._intake = intake
        self._speed = speed
        self.add_requirements(intake)

    def initialize(self) -> None:
        self._intake.set_speed(self._speed)

    def execute(self) -> None:
        self._intake.set_speed(self._speed)

    def end(self, interrupted: bool) -> None:
        self._intake.stop()


class StopIntake(Command):
    """Stops the intake once, then finishes."""

    def __init__(self, intake: Intake) -> None:
        super().__init__()
        self._intake = intake
        self.add_requirements(intake)

    def initialize(self) -> None:
        self._intake.stop()

    def is_finished(self) -> bool:
        return True
