"""Cascading elevator: hardware-free kinematics/goal logic + Phoenix 6 subsystem.

Two layers live here:

* ``CascadingElevator`` (with ``ElevatorConfig``) is pure Python -- no WPILib, no
  Phoenix. It owns the goal, level navigation, clamping and a trapezoidal motion
  profile stepped by ``update(dt)``, so it is easy to unit test.
* ``Elevator`` is the ``commands2`` subsystem. It steps the core every loop and sends
  the profiled drum position to a TalonFX (``PositionVoltage``). Open-loop voltage
  (``set_speed`` / ``start`` / ``stop``) is kept for manual control.

Units: meters, seconds, drum rotations (1 rotation = 2*pi rad). Kinematics::

    drum_rot = (height_m / cascade_ratio) / (2 * pi * drum_radius_m)

``cascade_ratio`` is carriage travel per unit of rope wound on the drum (1.0 for a
single-stage lift). The Talon applies the motor-to-drum gear ratio, so Phoenix
positions/velocities are in *drum* rotations.
"""

import math
from bisect import bisect_left, bisect_right
from collections.abc import Sequence
from dataclasses import dataclass
from numbers import Integral, Real
from typing import NamedTuple

import commands2
from phoenix6 import CANBus, configs, controls, hardware, signals, utils
from phoenix6.sim import ChassisReference

from constants import ElevatorConstants as EC
from constants import HardwareIds

# Heights closer together than this (meters) count as the same height.
_HEIGHT_EPS_M = 1e-9


def _as_float(value: object, allow_inf: bool = False) -> float | None:
    """``value`` as a float, or None for NaN, non-numbers, bools (and inf unless allowed)."""
    if isinstance(value, bool) or not isinstance(value, Real):
        return None
    number = float(value)
    if math.isnan(number) or (math.isinf(number) and not allow_inf):
        return None
    return number


def _positive(name: str, value: object) -> float:
    number = _as_float(value)
    if number is None or number <= 0.0:
        raise ValueError(f"{name} must be a finite number > 0, got {value!r}")
    return number


def _non_negative(name: str, value: object) -> float:
    number = _as_float(value)
    if number is None or number < 0.0:
        raise ValueError(f"{name} must be a finite number >= 0, got {value!r}")
    return number


def _finite(name: str, value: object) -> float:
    number = _as_float(value)
    if number is None:
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    return number


@dataclass(frozen=True)
class ElevatorConfig:
    """Validated, immutable elevator geometry, limits, levels and profile.

    ``level_heights_m`` is sorted and de-duplicated, and may be empty or hold a single
    level. ``initial_height_m`` defaults to ``min_height_m``.
    """

    drum_radius_m: float
    max_height_m: float
    min_height_m: float = 0.0
    cascade_ratio: float = 1.0
    level_heights_m: Sequence[float] = ()
    goal_tolerance_m: float = 0.01
    velocity_tolerance_mps: float = 0.01
    max_velocity_mps: float = 1.0
    max_acceleration_mps2: float = 4.0
    initial_height_m: float | None = None

    def __post_init__(self) -> None:
        put = object.__setattr__  # frozen dataclass: normalize in place
        put(self, "drum_radius_m", _positive("drum_radius_m", self.drum_radius_m))
        put(self, "cascade_ratio", _positive("cascade_ratio", self.cascade_ratio))
        put(
            self,
            "max_velocity_mps",
            _positive("max_velocity_mps", self.max_velocity_mps),
        )
        put(
            self,
            "max_acceleration_mps2",
            _positive("max_acceleration_mps2", self.max_acceleration_mps2),
        )
        put(
            self,
            "goal_tolerance_m",
            _non_negative("goal_tolerance_m", self.goal_tolerance_m),
        )
        put(
            self,
            "velocity_tolerance_mps",
            _non_negative("velocity_tolerance_mps", self.velocity_tolerance_mps),
        )
        put(self, "min_height_m", _finite("min_height_m", self.min_height_m))
        put(self, "max_height_m", _finite("max_height_m", self.max_height_m))
        if self.min_height_m > self.max_height_m:
            raise ValueError("min_height_m must be <= max_height_m")
        put(self, "level_heights_m", self._normalize_levels(self.level_heights_m))
        if self.initial_height_m is not None:
            start = _finite("initial_height_m", self.initial_height_m)
            put(
                self,
                "initial_height_m",
                min(max(start, self.min_height_m), self.max_height_m),
            )

    def _normalize_levels(self, levels: Sequence[float]) -> tuple[float, ...]:
        cleaned: list[float] = []
        for level in levels:
            value = _finite("level height", level)
            if (
                value < self.min_height_m - _HEIGHT_EPS_M
                or value > self.max_height_m + _HEIGHT_EPS_M
            ):
                raise ValueError(
                    f"level {value} m is outside "
                    f"[{self.min_height_m}, {self.max_height_m}] m"
                )
            cleaned.append(min(max(value, self.min_height_m), self.max_height_m))
        unique: list[float] = []
        for value in sorted(cleaned):
            if not unique or value - unique[-1] > _HEIGHT_EPS_M:
                unique.append(value)
        return tuple(unique)

    @classmethod
    def from_drum_diameter(
        cls,
        drum_diameter_m: float,
        max_height_m: float,
        **kwargs: float | Sequence[float] | None,
    ) -> "ElevatorConfig":
        """Build a config from the drum *diameter* instead of its radius."""
        radius = _positive("drum_diameter_m", drum_diameter_m) / 2.0
        return cls(
            drum_radius_m=radius,
            max_height_m=max_height_m,
            **kwargs,  # type: ignore[arg-type]
        )

    @classmethod
    def from_constants(cls) -> "ElevatorConfig":
        """The robot's configuration, taken from ``constants.ElevatorConstants``."""
        return cls(
            drum_radius_m=EC.DRUM_RADIUS_M,
            cascade_ratio=EC.CASCADE_RATIO,
            min_height_m=EC.MIN_HEIGHT_M,
            max_height_m=EC.MAX_HEIGHT_M,
            level_heights_m=EC.LEVEL_HEIGHTS_M,
            goal_tolerance_m=EC.GOAL_TOLERANCE_M,
            velocity_tolerance_mps=EC.VELOCITY_TOLERANCE_MPS,
            max_velocity_mps=EC.MAX_VELOCITY_MPS,
            max_acceleration_mps2=EC.MAX_ACCELERATION_MPS2,
        )


class DrumCommand(NamedTuple):
    """Profiled setpoints in drum rotations (for a motor controller)."""

    position_rot: float
    velocity_rps: float
    goal_rot: float


class CascadingElevator:
    """Hardware-free cascading elevator: goal, levels, clamping, motion profile.

    Step it with ``update(dt)`` and read ``get_drum_command()`` for motor setpoints.
    Invalid input (NaN, wrong types) never raises from commands -- they return
    False and leave the goal unchanged.
    """

    def __init__(self, config: ElevatorConfig) -> None:
        self._cfg = config
        self._levels: tuple[float, ...] = tuple(config.level_heights_m)
        start = (
            config.min_height_m
            if config.initial_height_m is None
            else config.initial_height_m
        )
        self._height_m = self._clamp_height(start)
        self._goal_m = self._height_m
        self._velocity_mps = 0.0

    @property
    def config(self) -> ElevatorConfig:
        return self._cfg

    @property
    def levels(self) -> tuple[float, ...]:
        """Sorted, unique level heights in meters."""
        return self._levels

    @property
    def velocity_mps(self) -> float:
        return self._velocity_mps

    # --- Conversions ---

    def meters_to_drum_rot(self, meters: float) -> float:
        """Carriage travel (m) -> drum rotations; also m/s -> rotations/s.

        ``rot = meters / cascade_ratio / (2 * pi * drum_radius_m)``. No clamping.
        Raises ValueError for NaN, infinity, or a non-number.
        """
        value = _finite("meters", meters)
        return value / self._cfg.cascade_ratio / (math.tau * self._cfg.drum_radius_m)

    def drum_rot_to_meters(self, rotations: float) -> float:
        """Inverse of ``meters_to_drum_rot`` (drum rotations -> carriage meters)."""
        value = _finite("rotations", rotations)
        return value * self._cfg.cascade_ratio * math.tau * self._cfg.drum_radius_m

    # --- Internal helpers ---

    def _clamp_height(self, height_m: float) -> float:
        """Clamp to [min, max]. +/-inf clamps; NaN / non-numbers raise ValueError."""
        value = _as_float(height_m, allow_inf=True)
        if value is None:
            raise ValueError(f"height must be a real, non-NaN number, got {height_m!r}")
        return min(max(value, self._cfg.min_height_m), self._cfg.max_height_m)

    def _nearest_level_index(self, height_m: float) -> int | None:
        """Index of the level closest to ``height_m`` (ties -> lower); None if no levels."""
        value = _as_float(height_m, allow_inf=True)
        if value is None:
            raise ValueError(f"height must be a real, non-NaN number, got {height_m!r}")
        if not self._levels:
            return None
        return min(
            range(len(self._levels)),
            key=lambda i: (abs(self._levels[i] - value), i),
        )

    # --- Getters ---

    def get_height_m(self) -> float:
        """Current carriage height (m)."""
        return self._height_m

    def get_goal_m(self) -> float:
        """Current goal height (m)."""
        return self._goal_m

    def get_level_index(self) -> int | None:
        """Index of the level nearest the current height; None if no levels."""
        return self._nearest_level_index(self._height_m)

    def at_goal(
        self, tolerance_m: float | None = None, require_settled: bool = True
    ) -> bool:
        """Within tolerance of the goal (and not moving, if ``require_settled``).

        An invalid tolerance (NaN, negative, non-number) returns False.
        """
        raw = self._cfg.goal_tolerance_m if tolerance_m is None else tolerance_m
        tol = _as_float(raw)
        if tol is None or tol < 0.0:
            return False
        if abs(self._goal_m - self._height_m) > tol:
            return False
        return (
            not require_settled
            or abs(self._velocity_mps) <= self._cfg.velocity_tolerance_mps
        )

    # --- Commands ---

    def set_height_m(self, height_m: float) -> bool:
        """Clamp ``height_m`` and make it the goal. False (goal unchanged) if invalid."""
        try:
            self._goal_m = self._clamp_height(height_m)
        except ValueError:
            return False
        return True

    def go_to_level(self, level_index: int) -> bool:
        """Target a level; out-of-range integers clamp to the first/last level.

        False if there are no levels or ``level_index`` is not an integer.
        """
        if not self._levels:
            return False
        if isinstance(level_index, bool) or not isinstance(level_index, Integral):
            return False
        index = min(max(int(level_index), 0), len(self._levels) - 1)
        return self.set_height_m(self._levels[index])

    def next_level(self) -> bool:
        """Target the first level above the goal (stays at the top level)."""
        if not self._levels:
            return False
        index = bisect_right(self._levels, self._goal_m + _HEIGHT_EPS_M)
        return self.go_to_level(min(index, len(self._levels) - 1))

    def previous_level(self) -> bool:
        """Target the first level below the goal (stays at the bottom level)."""
        if not self._levels:
            return False
        index = bisect_left(self._levels, self._goal_m - _HEIGHT_EPS_M) - 1
        return self.go_to_level(max(index, 0))

    def hold(self) -> None:
        """Stop now: goal = current clamped height, velocity = 0."""
        self._height_m = self._clamp_height(self._height_m)
        self._goal_m = self._height_m
        self._velocity_mps = 0.0

    # --- Step / feedback hooks ---

    def update(self, dt: float) -> float:
        """Advance the trapezoidal profile by ``dt`` seconds; returns the height (m).

        Accel- and velocity-limited, brakes to stop at the goal, and snaps exactly onto
        it on arrival (no overshoot, no drift). Invalid or non-positive ``dt`` is ignored.
        """
        step_s = _as_float(dt)
        if step_s is None or step_s <= 0.0:
            return self._height_m

        error = self._goal_m - self._height_m
        if abs(error) <= _HEIGHT_EPS_M:
            self._height_m, self._velocity_mps = self._goal_m, 0.0
            return self._height_m

        accel = self._cfg.max_acceleration_mps2
        braking_limit = math.sqrt(2.0 * accel * abs(error))
        target_v = math.copysign(min(self._cfg.max_velocity_mps, braking_limit), error)
        max_dv = accel * step_s
        self._velocity_mps += min(max(target_v - self._velocity_mps, -max_dv), max_dv)

        travel = self._velocity_mps * step_s
        if travel * error > 0.0 and abs(travel) >= abs(error):
            self._height_m, self._velocity_mps = self._goal_m, 0.0
            return self._height_m

        new_height = self._height_m + travel
        clamped = self._clamp_height(new_height)
        if clamped != new_height:
            self._velocity_mps = 0.0
        self._height_m = clamped
        return self._height_m

    def sync_height_m(self, height_m: float, velocity_mps: float = 0.0) -> bool:
        """Overwrite state with measured feedback. False if either value isn't finite."""
        height = _as_float(height_m)
        velocity = _as_float(velocity_mps)
        if height is None or velocity is None:
            return False
        self._height_m = self._clamp_height(height)
        self._velocity_mps = velocity
        return True

    def get_drum_command(self) -> DrumCommand:
        """Drum-side setpoints (rotations, rotations/s) for a motor controller."""
        return DrumCommand(
            position_rot=self.meters_to_drum_rot(self._height_m),
            velocity_rps=self.meters_to_drum_rot(self._velocity_mps),
            goal_rot=self.meters_to_drum_rot(self._goal_m),
        )


class Elevator(commands2.Subsystem):
    """Cascading elevator on one TalonFX (Phoenix 6), winched by a drum.

    Closed-loop is the default: ``CascadingElevator`` generates a profiled drum
    position each ``periodic()`` and the Talon's ``PositionVoltage`` loop tracks it.
    ``set_speed`` / ``start`` / ``stop`` switch to open-loop voltage (manual); the next
    closed-loop call (``set_height_m``, ``go_to_level``, ``hold`` ...) re-captures the
    measured height and takes over again.

    The Talon position is zeroed at boot assuming the elevator is stowed at
    ``MIN_HEIGHT_M``. Forward/reverse soft limits stop the motor at the height limits.
    """

    def __init__(self, config: ElevatorConfig | None = None) -> None:
        super().__init__()
        self._core = CascadingElevator(config or ElevatorConfig.from_constants())
        self._open_loop = True  # nothing commanded yet: stay neutral until asked

        bus = CANBus(HardwareIds.CAN_BUS)
        self._motor = hardware.TalonFX(HardwareIds.ELEVATOR_MOTOR_CAN, bus)

        cfg = configs.TalonFXConfiguration()
        cfg.motor_output.inverted = (
            signals.InvertedValue.CLOCKWISE_POSITIVE
            if EC.INVERTED
            else signals.InvertedValue.COUNTER_CLOCKWISE_POSITIVE
        )
        cfg.motor_output.neutral_mode = signals.NeutralModeValue.BRAKE
        cfg.current_limits.stator_current_limit = EC.STATOR_LIMIT_A
        cfg.current_limits.stator_current_limit_enable = True
        cfg.current_limits.supply_current_limit = EC.SUPPLY_LIMIT_A
        cfg.current_limits.supply_current_limit_enable = True
        # Phoenix positions/velocities are in drum rotations.
        cfg.feedback.sensor_to_mechanism_ratio = EC.GEAR_RATIO
        cfg.slot0.k_p = EC.KP
        cfg.slot0.k_d = EC.KD
        cfg.slot0.k_s = EC.KS
        cfg.slot0.k_v = EC.KV
        cfg.slot0.k_g = EC.KG
        cfg.slot0.gravity_type = signals.GravityTypeValue.ELEVATOR_STATIC
        limits = self._core.config
        cfg.software_limit_switch.forward_soft_limit_enable = True
        cfg.software_limit_switch.forward_soft_limit_threshold = (
            self._core.meters_to_drum_rot(limits.max_height_m)
        )
        cfg.software_limit_switch.reverse_soft_limit_enable = True
        cfg.software_limit_switch.reverse_soft_limit_threshold = (
            self._core.meters_to_drum_rot(limits.min_height_m)
        )
        self._motor.configurator.apply(cfg)
        self._motor.set_position(self._core.get_drum_command().position_rot)

        self._position = self._motor.get_position()
        self._velocity = self._motor.get_velocity()

        self._voltage = controls.VoltageOut(0.0, enable_foc=EC.USE_FOC)
        self._neutral = controls.NeutralOut()
        self._position_request = controls.PositionVoltage(0.0, enable_foc=EC.USE_FOC)

        if utils.is_simulation():
            self._init_sim()

    # --- Conversions ---

    def meters_to_drum_rot(self, meters: float) -> float:
        """Carriage travel (m) -> drum rotations. See ``CascadingElevator``."""
        return self._core.meters_to_drum_rot(meters)

    # --- State (measured from the Talon) ---

    def get_height_m(self) -> float:
        """Measured carriage height (m)."""
        self._position.refresh()
        return self._core.drum_rot_to_meters(self._position.value)

    def _get_velocity_mps(self) -> float:
        self._velocity.refresh()
        return self._core.drum_rot_to_meters(self._velocity.value)

    def get_goal_m(self) -> float:
        """Current goal height (m)."""
        return self._core.get_goal_m()

    def get_level_index(self) -> int | None:
        """Level nearest the measured height; None if no levels are configured."""
        return self._core._nearest_level_index(self.get_height_m())

    def at_goal(
        self, tolerance_m: float | None = None, require_settled: bool = True
    ) -> bool:
        """Profile finished AND the measured height is within tolerance of the goal.

        With ``require_settled`` the measured speed must also be near zero. Always
        False while in open-loop (manual) mode or for an invalid tolerance.
        """
        if self._open_loop or not self._core.at_goal(tolerance_m, require_settled):
            return False
        raw = self._core.config.goal_tolerance_m if tolerance_m is None else tolerance_m
        tol = _as_float(raw)
        if tol is None or abs(self._core.get_goal_m() - self.get_height_m()) > tol:
            return False
        return (
            not require_settled
            or abs(self._get_velocity_mps()) <= self._core.config.velocity_tolerance_mps
        )

    # --- Closed-loop commands ---

    def _enter_closed_loop(self) -> None:
        """Leave open-loop mode, holding wherever the carriage actually is."""
        if self._open_loop:
            self._core.sync_height_m(self.get_height_m(), 0.0)
            self._core.hold()
            self._open_loop = False

    def set_height_m(self, height_m: float) -> bool:
        """Clamp ``height_m`` and drive there. False (goal unchanged) if invalid."""
        self._enter_closed_loop()
        return self._core.set_height_m(height_m)

    def go_to_level(self, level_index: int) -> bool:
        """Drive to a level (index clamped). False if no levels / not an integer."""
        self._enter_closed_loop()
        return self._core.go_to_level(level_index)

    def next_level(self) -> bool:
        """Drive to the next higher level (stays at the top level)."""
        self._enter_closed_loop()
        return self._core.next_level()

    def previous_level(self) -> bool:
        """Drive to the next lower level (stays at the bottom level)."""
        self._enter_closed_loop()
        return self._core.previous_level()

    def hold(self) -> None:
        """Stop the profile and hold the current height."""
        self._enter_closed_loop()
        self._core.hold()

    # --- Open-loop (manual) ---

    def set_speed(self, speed: float) -> None:
        """Run at a fraction of ``ElevatorConstants.RUN_VOLTS`` (``-1``..``1``)."""
        self._open_loop = True
        self._motor.set_control(self._voltage.with_output(speed * EC.RUN_VOLTS))

    def start(self) -> None:
        """Run up at full ``ElevatorConstants.RUN_VOLTS``."""
        self.set_speed(1.0)

    def stop(self) -> None:
        """Brake to a stop (neutral output, open-loop)."""
        self._open_loop = True
        self._motor.set_control(self._neutral)

    # --- Scheduler hooks ---

    def periodic(self) -> None:
        if self._open_loop:
            return
        self._core.update(EC.LOOP_PERIOD_S)
        drum = self._core.get_drum_command()
        self._motor.set_control(
            self._position_request.with_position(drum.position_rot).with_velocity(
                drum.velocity_rps
            )
        )

    # --- Simulation physics ---

    def _init_sim(self) -> None:
        # Imported here, not at module level (same reason as SwerveModule).
        from wpilib import RobotController
        from wpilib.simulation import DCMotorSim
        from wpimath import DCMotor, Models

        self._battery_voltage = RobotController.get_battery_voltage
        motor = DCMotor.kraken_x60(1)
        self._sim = DCMotorSim(
            Models.single_jointed_arm_from_physical_constants(
                motor, EC.SIM_MOI, EC.GEAR_RATIO
            ),
            motor,
        )
        start_rot = self._core.get_drum_command().position_rot
        self._sim.set_state(start_rot * math.tau, 0.0)
        sim_state = self._motor.sim_state
        sim_state.set_motor_type(sim_state.MotorType.KRAKEN_X60)
        sim_state.orientation = (
            ChassisReference.CLOCKWISE_POSITIVE
            if EC.INVERTED
            else ChassisReference.COUNTER_CLOCKWISE_POSITIVE
        )

    def simulation_periodic(self) -> None:
        """Advance the drum physics and feed the result to the simulated Talon."""
        sim_state = self._motor.sim_state
        sim_state.set_supply_voltage(self._battery_voltage())
        self._sim.set_input_voltage(sim_state.motor_voltage)
        self._sim.update(EC.LOOP_PERIOD_S)
        drum_rot = self._sim.get_angular_position() / math.tau
        drum_rps = self._sim.get_angular_velocity() / math.tau
        sim_state.set_raw_rotor_position(drum_rot * EC.GEAR_RATIO)
        sim_state.set_rotor_velocity(drum_rps * EC.GEAR_RATIO)
