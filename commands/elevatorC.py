"""Elevator commands: go to a level, step up/down, hold, or stop.

Each command wraps one ``subsystems/elevator.py`` function (same pattern as
``Intake_C.py``). Button bindings live in ``RobotContainer.configure_bindings``.
"""

from commands2 import Command

from subsystems.elevator import Elevator


class GoToElevatorLevel(Command):
    """Moves to ``ElevatorConstants.LEVELS_M[level]``; finishes once at target."""

    def __init__(self, elevator: Elevator, level: int) -> None:
        super().__init__()
        self._elevator = elevator
        self._level = level
        self.add_requirements(elevator)

    def initialize(self) -> None:
        self._elevator.go_to_level(self._level)

    def is_finished(self) -> bool:
        return self._elevator.at_target()

    def end(self, interrupted: bool) -> None:
        # If cut short, keep driving to the target level rather than going limp.
        if interrupted:
            self._elevator.hold()


class NextElevatorLevel(Command):
    """Goes up one level, then finishes once at target."""

    def __init__(self, elevator: Elevator) -> None:
        super().__init__()
        self._elevator = elevator # Hello
        self.add_requirements(elevator)

    def initialize(self) -> None:
        self._elevator.next_level()

    def is_finished(self) -> bool:
        return self._elevator.at_target()

    def end(self, interrupted: bool) -> None:
        if interrupted:
            self._elevator.hold()


class PreviousElevatorLevel(Command):
    """Goes down one level, then finishes once at target."""

    def __init__(self, elevator: Elevator) -> None:
        super().__init__()
        self._elevator = elevator
        self.add_requirements(elevator)

    def initialize(self) -> None:
        self._elevator.previous_level()

    def is_finished(self) -> bool:
        return self._elevator.at_target()

    def end(self, interrupted: bool) -> None:
        if interrupted:
            self._elevator.hold()


class HoldElevator(Command):
    """Holds the current level until cancelled (good as a default command)."""

    def __init__(self, elevator: Elevator) -> None:
        super().__init__()
        self._elevator = elevator
        self.add_requirements(elevator)

    def initialize(self) -> None:
        self._elevator.hold()

    def execute(self) -> None:
        self._elevator.hold()


class StopElevator(Command):
    """Neutral output once, then finishes."""

    def __init__(self, elevator: Elevator) -> None:
        super().__init__()
        self._elevator = elevator
        self.add_requirements(elevator)

    def initialize(self) -> None:
        self._elevator.stop()

    def is_finished(self) -> bool:
        return True


