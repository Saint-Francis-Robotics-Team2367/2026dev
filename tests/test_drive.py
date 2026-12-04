"""Teleop slow mode: holding the right bumper scales drive speed to 30%.

Align(A) must be unaffected, so these also check that its stick fallback still runs
at full speed while the bumper is held. Uses fakes (no Phoenix devices) so the math
and decisions are checked directly.
"""

import commands2
import pytest
from wpilib.simulation import DriverStationSim, NiDsXboxControllerSim
from wpimath import Pose2d, apply_deadband

import commands.align as align
from commands.align import AlignToTag
from commands.drive import DriveByController
from constants import DriveConstants, OIConstants


class _FakeDrivetrain(commands2.Subsystem):
    def __init__(self) -> None:
        super().__init__()
        self.drives: list[tuple[float, float, float, bool]] = []

    def get_pose(self) -> Pose2d:
        return Pose2d()

    def drive(self, vx, vy, omega, field_relative=True) -> None:
        self.drives.append((vx, vy, omega, field_relative))

    def show_target(self, pose) -> None:
        pass


class _FakeQuestNav:
    def pose_trusted(self) -> bool:
        return False  # Align falls back to the sticks.


class _FakeBumper:
    """Stands in for the Trigger that ``right_bumper()`` returns."""

    def __init__(self, controller: "_FakeController") -> None:
        self._controller = controller

    def get_as_boolean(self) -> bool:
        return self._controller.bumper_held


class _FakeController:
    """Raw HID axes (forward is -Y, left is -X) plus the right bumper."""

    def __init__(self, left_x=0.0, left_y=0.0, right_x=0.0, right_bumper=False) -> None:
        self.left_x, self.left_y, self.right_x = left_x, left_y, right_x
        self.bumper_held = right_bumper

    def get_left_x(self) -> float:
        return self.left_x

    def get_left_y(self) -> float:
        return self.left_y

    def get_right_x(self) -> float:
        return self.right_x

    def right_bumper(self) -> _FakeBumper:
        return _FakeBumper(self)


def _run_drive(controller: _FakeController) -> tuple[float, float, float, bool]:
    drivetrain = _FakeDrivetrain()
    command = DriveByController(drivetrain, controller)  # type: ignore[arg-type]
    command.execute()
    return drivetrain.drives[-1]


def test_slow_mode_scale_is_30_percent_in_constants() -> None:
    assert DriveConstants.SLOW_MODE_SCALE == pytest.approx(0.3)


def test_right_bumper_held_drives_at_30_percent_on_every_axis() -> None:
    full = _run_drive(_FakeController(left_x=0.5, left_y=-1.0, right_x=0.8))
    slow = _run_drive(
        _FakeController(left_x=0.5, left_y=-1.0, right_x=0.8, right_bumper=True)
    )
    assert slow[:3] == pytest.approx(tuple(0.3 * v for v in full[:3]))
    assert slow[3] is True  # still field-relative
    assert slow[0] == pytest.approx(0.3 * DriveConstants.MAX_SPEED_MPS)
    # Right stick right is clockwise (negative omega); the deadband rescales 0.8.
    stick = apply_deadband(0.8, OIConstants.DEADBAND)
    assert slow[2] == pytest.approx(-0.3 * stick * DriveConstants.MAX_ANGULAR_SPEED_RPS)


def test_releasing_the_bumper_returns_to_full_speed() -> None:
    controller = _FakeController(left_y=-1.0, right_x=1.0, right_bumper=True)
    drivetrain = _FakeDrivetrain()
    command = DriveByController(drivetrain, controller)  # type: ignore[arg-type]

    command.execute()
    assert drivetrain.drives[-1][0] == pytest.approx(0.3 * DriveConstants.MAX_SPEED_MPS)

    controller.bumper_held = False
    command.execute()
    assert drivetrain.drives[-1][0] == pytest.approx(DriveConstants.MAX_SPEED_MPS)
    assert drivetrain.drives[-1][2] == pytest.approx(
        -DriveConstants.MAX_ANGULAR_SPEED_RPS
    )


def test_align_fallback_is_not_slowed_by_the_bumper(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Align(A) with QuestNav untrusted hands the sticks through unchanged, so the
    # bumper must not scale it.
    monkeypatch.setattr(align, "log", lambda line: None)
    drivetrain = _FakeDrivetrain()
    controller = _FakeController(left_y=-1.0, right_x=1.0, right_bumper=True)
    command = AlignToTag(
        drivetrain,  # type: ignore[arg-type]
        _FakeQuestNav(),  # type: ignore[arg-type]
        controller,  # type: ignore[arg-type]
    )
    command.initialize()
    command.execute()
    vx, vy, omega, field_relative = drivetrain.drives[-1]
    assert vx == pytest.approx(DriveConstants.MAX_SPEED_MPS)
    assert (vy, field_relative) == (0.0, True)
    assert omega == pytest.approx(-DriveConstants.MAX_ANGULAR_SPEED_RPS)


# --- Through the real container and a simulated gamepad -----------------------


def _press(pad: NiDsXboxControllerSim, scheduler, **buttons: bool) -> None:
    for name, value in buttons.items():
        getattr(pad, f"set_{name}_button")(value)
    pad.notify_new_data()
    DriverStationSim.notify_new_data()
    # Twice: a default command is scheduled at the end of one run, executed in the next.
    scheduler.run()
    scheduler.run()


def test_real_bumper_binding_scales_teleop_but_not_align(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from robotcontainer import RobotContainer

    monkeypatch.setattr(align, "log", lambda line: None)
    scheduler = commands2.CommandScheduler.get_instance()
    container = RobotContainer()
    drives: list[tuple[float, float, float]] = []
    monkeypatch.setattr(
        container.drivetrain,
        "drive",
        lambda vx, vy, omega, field_relative=True: drives.append((vx, vy, omega)),
    )
    pad = NiDsXboxControllerSim(OIConstants.DRIVER_CONTROLLER_PORT)
    try:
        DriverStationSim.set_enabled(True)
        pad.set_left_y(-1.0)  # full stick forward
        pad.set_right_x(-1.0)  # full stick left (CCW)

        _press(pad, scheduler)
        assert drives[-1][0] == pytest.approx(DriveConstants.MAX_SPEED_MPS)
        assert drives[-1][2] == pytest.approx(DriveConstants.MAX_ANGULAR_SPEED_RPS)

        _press(pad, scheduler, right_bumper=True)
        assert drives[-1][0] == pytest.approx(0.3 * DriveConstants.MAX_SPEED_MPS)
        assert drives[-1][2] == pytest.approx(
            0.3 * DriveConstants.MAX_ANGULAR_SPEED_RPS
        )

        _press(pad, scheduler, right_bumper=False)
        assert drives[-1][0] == pytest.approx(DriveConstants.MAX_SPEED_MPS)

        # Align(A) with the bumper held: still the controller's output, unscaled.
        _press(pad, scheduler, right_bumper=True, a=True)
        assert scheduler.is_scheduled(container.align_command)
        expected = container.align_command.calculate(container.drivetrain.get_pose())
        assert drives[-1] == pytest.approx(expected)
    finally:
        # The sim gamepad outlives this test; leave it neutral for the next one.
        pad.set_left_y(0.0)
        pad.set_right_x(0.0)
        pad.set_a_button(False)
        pad.set_right_bumper_button(False)
        pad.notify_new_data()
        DriverStationSim.set_enabled(False)
        DriverStationSim.notify_new_data()
        scheduler.cancel_all()
        scheduler.unregister_all_subsystems()
        scheduler.get_active_button_loop().clear()
