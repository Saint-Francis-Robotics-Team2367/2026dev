from commands2 import Command

from subsystems.intake import Intake

class StartIntake(Command):
    """Command to start the intake motor."""

    def __init__(self, intake: Intake) -> None:
        super().__init__()
        self.add_requirements(intake)
        self._intake = intake

    def initialize(self) -> None:
        self._intake.run_intake()
    # runs until it is interrupted or canceled, so we don't need to do anything in execute
    def execute(self) -> None:
        self._intake.run_intake()
    #runs until it is interrupted or canceled, so we don't need to do anything in execute
    def end(self, interrupted: bool) -> None:
        self._intake.stop_intake()
    #runs until it is interrupted or canceled, so we don't need to do anything in execute



class setIntakeSpeed(Command):
    """Command to set the intake motor speed."""

    def __init__(self, intake: Intake, speed: float) -> None:
        super().__init__()
        self.add_requirements(intake)
        self._intake = intake
        self._speed = speed

    def initialize(self) -> None:
        self._intake.set_intake_speed(self._speed)

    def execute(self) -> None:
        self._intake.set_intake_speed(self._speed)

    def end(self, interrupted: bool) -> None:
        self._intake.stop_intake()


class StopIntake(Command):
    """Command to stop the intake motor."""
    
    def __init__(self, intake: Intake) -> None:
        super().__init__()
        self.add_requirements(intake)
        self._intake = intake

    def initialize(self) -> None:
        self._intake.stop_intake()

    def is_finished(self) -> bool:
        return True
