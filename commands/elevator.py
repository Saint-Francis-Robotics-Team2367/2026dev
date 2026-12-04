"""Elevator commands: go to a height or preset level, or hold the current goal."""

from commands2 import Command

from subsystems.elevator import Elevator


class GoToElevatorHeight(Command):
    """Motion Magic to a carriage height (meters); finishes when within tolerance."""

    def __init__(self, elevator: Elevator, height_m: float) -> None:
        super().__init__()
        self._elevator = elevator
        self._height_m = height_m
        self.add_requirements(elevator)

    def initialize(self) -> None:
        self._elevator.set_height_m(self._height_m)

    def execute(self) -> None:
        self._elevator.set_height_m(self._height_m)

    def is_finished(self) -> bool:
        return self._elevator.at_goal()


class GoToElevatorLevel(Command):
    """Motion Magic to a preset ``LEVELS_M`` index; finishes when within tolerance."""

    def __init__(self, elevator: Elevator, level_index: int) -> None:
        super().__init__()
        self._elevator = elevator
        self._level_index = level_index
        self.add_requirements(elevator)

    def initialize(self) -> None:
        self._elevator.go_to_level(self._level_index)

    def execute(self) -> None:
        self._elevator.go_to_level(self._level_index)

    def is_finished(self) -> bool:
        return self._elevator.at_goal()


class NextElevatorLevel(Command):
    """Step one preset level up; finishes when that level is reached."""

    def __init__(self, elevator: Elevator) -> None:
        super().__init__()
        self._elevator = elevator
        self.add_requirements(elevator)

    def initialize(self) -> None:
        self._elevator.next_level()

    def execute(self) -> None:
        # Keep commanding the (already advanced) level index.
        self._elevator.go_to_level(self._elevator.get_level_index())

    def is_finished(self) -> bool:
        return self._elevator.at_goal()


class PreviousElevatorLevel(Command):
    """Step one preset level down; finishes when that level is reached."""

    def __init__(self, elevator: Elevator) -> None:
        super().__init__()
        self._elevator = elevator
        self.add_requirements(elevator)

    def initialize(self) -> None:
        self._elevator.previous_level()

    def execute(self) -> None:
        self._elevator.go_to_level(self._elevator.get_level_index())

    def is_finished(self) -> bool:
        return self._elevator.at_goal()


class HoldElevator(Command):
    """Default: keep Motion Magic on the last goal height (does not finish)."""

    def __init__(self, elevator: Elevator) -> None:
        super().__init__()
        self._elevator = elevator
        self.add_requirements(elevator)

    def initialize(self) -> None:
        self._elevator.hold()

    def execute(self) -> None:
        self._elevator.hold()
