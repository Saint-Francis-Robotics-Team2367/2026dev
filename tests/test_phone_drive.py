"""End to end: with the Driver Station enabled (Phoenix only takes its enable from
the DS on this robot), a phone enabled in teleop with the stick forward must command
the swerve modules, and a disabled or silent phone must not."""

import time

import commands2
import ntcore
import pytest
from wpilib.simulation import DriverStationSim

from robotcontainer import RobotContainer


def _phone_frames(inst: ntcore.NetworkTableInstance):
    pubs = {
        "axes": inst.get_double_array_topic("/Fether/axes").publish(),
        "buttons": inst.get_boolean_array_topic("/Fether/buttons").publish(),
        "heartbeat": inst.get_integer_topic("/Fether/heartbeat").publish(),
        "mode": inst.get_string_topic("/Fether/mode").publish(),
        "enabled": inst.get_boolean_topic("/Fether/enabled").publish(),
    }
    beat = 0

    def send(axes: list[float], enabled: bool = True) -> None:
        nonlocal beat
        beat += 1
        pubs["axes"].set(axes)
        pubs["buttons"].set([False] * 12)
        pubs["mode"].set("teleop")
        pubs["enabled"].set(enabled)
        pubs["heartbeat"].set(beat)

    return send


def _speeds(container: RobotContainer, send, axes, **kw) -> float:
    """Send frames and run the scheduler; return the largest wheel speed commanded."""
    sent: list = []
    for module in container.drivetrain._modules:
        module.set_desired_state = sent.append  # type: ignore[method-assign]
    scheduler = commands2.CommandScheduler.get_instance()
    for _ in range(40):
        send(axes, **kw)
        time.sleep(0.005)
        scheduler.run()
    return max((abs(s.velocity) for s in sent), default=0.0)


@pytest.fixture
def container():
    scheduler = commands2.CommandScheduler.get_instance()
    c = RobotContainer()
    DriverStationSim.set_enabled(True)
    DriverStationSim.notify_new_data()
    yield c
    DriverStationSim.set_enabled(False)
    DriverStationSim.notify_new_data()
    c.driver_controller.close()
    scheduler.cancel_all()
    scheduler.unregister_all_subsystems()
    scheduler.get_active_button_loop().clear()


def test_enabled_phone_drives(container) -> None:
    send = _phone_frames(ntcore.NetworkTableInstance.get_default())
    assert _speeds(container, send, [0.0, -1.0, 0.0, 0.0]) > 0.5


def test_disabled_phone_does_not_drive(container) -> None:
    send = _phone_frames(ntcore.NetworkTableInstance.get_default())
    assert _speeds(container, send, [0.0, -1.0, 0.0, 0.0], enabled=False) == 0.0


def test_phone_going_silent_stops_the_robot(container) -> None:
    send = _phone_frames(ntcore.NetworkTableInstance.get_default())
    assert _speeds(container, send, [0.0, -1.0, 0.0, 0.0]) > 0.5

    sent: list = []
    for module in container.drivetrain._modules:
        module.set_desired_state = sent.append  # type: ignore[method-assign]
    time.sleep(0.3)  # past the 250 ms watchdog, with no frames sent
    commands2.CommandScheduler.get_instance().run()
    assert sent and max(abs(s.velocity) for s in sent) == 0.0
