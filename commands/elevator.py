"""Elevator commands: manual (open-loop) and closed-loop height / level control."""

from commands2 import Command

from subsystems.elevator import Elevator


class StartElevator(Command):
    """Runs the elevator up at full voltage until cancelled; stops when it ends."""

    def __init__(self, elevator: Elevator) -> None:
        super().__init__()
        self._elevator = elevator
        self.add_requirements(elevator)

    def initialize(self) -> None:
        self._elevator.start()

    def execute(self) -> None:
        self._elevator.start()

    def end(self, interrupted: bool) -> None:
        self._elevator.stop()


class SetElevatorSpeed(Command):
    """Runs the elevator at a fixed speed (``-1``..``1``) until cancelled."""

    def __init__(self, elevator: Elevator, speed: float) -> None:
        super().__init__()
        self._elevator = elevator
        self._speed = speed
        self.add_requirements(elevator)

    def initialize(self) -> None:
        self._elevator.set_speed(self._speed)

    def execute(self) -> None:
        self._elevator.set_speed(self._speed)

    def end(self, interrupted: bool) -> None:
        self._elevator.stop()


class StopElevator(Command):
    """Stops the elevator once, then finishes."""

    def __init__(self, elevator: Elevator) -> None:
        super().__init__()
        self._elevator = elevator
        self.add_requirements(elevator)

    def initialize(self) -> None:
        self._elevator.stop()

    def is_finished(self) -> bool:
        return True


class ElevatorToHeight(Command):
    """Drives to ``height_m`` (clamped to the limits); finishes once at the goal.

    An invalid height (NaN) is rejected and the command ends immediately. If the
    command is interrupted the elevator holds wherever it is.
    """

    def __init__(self, elevator: Elevator, height_m: float) -> None:
        super().__init__()
        self._elevator = elevator
        self._height_m = height_m
        self._accepted = False
        self.add_requirements(elevator)

    def initialize(self) -> None:
        self._accepted = self._elevator.set_height_m(self._height_m)

    def is_finished(self) -> bool:
        return not self._accepted or self._elevator.at_goal()

    def end(self, interrupted: bool) -> None:
        if interrupted:
            self._elevator.hold()


class ElevatorToLevel(Command):
    """Drives to a discrete level index (clamped); finishes once at the goal."""

    def __init__(self, elevator: Elevator, level_index: int) -> None:
        super().__init__()
        self._elevator = elevator
        self._level_index = level_index
        self._accepted = False
        self.add_requirements(elevator)

    def initialize(self) -> None:
        self._accepted = self._elevator.go_to_level(self._level_index)

    def is_finished(self) -> bool:
        return not self._accepted or self._elevator.at_goal()

    def end(self, interrupted: bool) -> None:
        if interrupted:
            self._elevator.hold()


class ElevatorNextLevel(Command):
    """Steps up one level (stays at the top); finishes once at the goal."""

    def __init__(self, elevator: Elevator) -> None:
        super().__init__()
        self._elevator = elevator
        self._accepted = False
        self.add_requirements(elevator)

    def initialize(self) -> None:
        self._accepted = self._elevator.next_level()

    def is_finished(self) -> bool:
        return not self._accepted or self._elevator.at_goal()

    def end(self, interrupted: bool) -> None:
        if interrupted:
            self._elevator.hold()


class ElevatorPreviousLevel(Command):
    """Steps down one level (stays at the bottom); finishes once at the goal."""

    def __init__(self, elevator: Elevator) -> None:
        super().__init__()
        self._elevator = elevator
        self._accepted = False
        self.add_requirements(elevator)

    def initialize(self) -> None:
        self._accepted = self._elevator.previous_level()

    def is_finished(self) -> bool:
        return not self._accepted or self._elevator.at_goal()

    def end(self, interrupted: bool) -> None:
        if interrupted:
            self._elevator.hold()


class HoldElevator(Command):
    """Holds the current height until cancelled (good as a default command)."""

    def __init__(self, elevator: Elevator) -> None:
        super().__init__()
        self._elevator = elevator
        self.add_requirements(elevator)

    def initialize(self) -> None:
        self._elevator.hold()
