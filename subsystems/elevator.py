"""Cascade elevator subsystem (Phoenix 6 TalonFX, Motion Magic position control)."""

import commands2
from phoenix6 import CANBus, configs, controls, hardware, signals

from constants import HardwareIds, ElevatorConstants as EC


class Elevator(commands2.Subsystem):
    def __init__(self) -> None:
        super().__init__()
        bus = CANBus(HardwareIds.CAN_BUS)
        self._motor1 = hardware.TalonFX(HardwareIds.ELEVATOR_MOTOR_CAN, bus)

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

        cfg.feedback.sensor_to_mechanism_ratio = EC.GEAR_RATIO

        cfg.slot0.k_p = EC.KP
        cfg.slot0.k_d = EC.KD
        cfg.slot0.k_g = EC.KG
        cfg.slot0.gravity_type = signals.GravityTypeValue.ELEVATOR_STATIC

        cfg.motion_magic.motion_magic_cruise_velocity = EC.MM_CRUISE_ROT_PER_S
        cfg.motion_magic.motion_magic_acceleration = EC.MM__ACCEL_ROT_PER_S2

        cfg.software_limit_switch.reverse_soft_limit_enable = True
        cfg.software_limit_switch.reverse_soft_limit_threshold = self._height_to_rot(
            EC.MIN_HEIGHT_M
        )
        cfg.software_limit_switch.forward_soft_limit_enable = True
        cfg.software_limit_switch.forward_soft_limit_threshold = self._height_to_rot(
            EC.MAX_HEIGHT_M
        )
        self._motor1.configurator.apply(cfg)

        self._motor1.set_position(EC.ENCODER_OFFEST_ROT)

        self._position = self._motor1.get_position()
        self._motion_magic = controls.MotionMagicVoltage(0.0)
        self._neutral = controls.NeutralOut()

        self._level = 0
        self._target_m: float | None = None

    @staticmethod
    def _height_to_rot(height_m: float) -> float:
        """Carriage height (m) -> drum rotations."""
        return height_m / EC.METERS_PER_DRUM_ROT

    @staticmethod
    def _clamp_height(height_m: float) -> float:
        return max(EC.MIN_HEIGHT_M, min(EC.MAX_HEIGHT_M, height_m))

    def get_height_m(self) -> float:
        """Current carriage height in meters."""
        self._position.refresh()
        return self._position.value * EC.METERS_PER_DRUM_ROT

    def get_level(self) -> int:
        """Index (into ``ElevatorConstants.LEVELS_M``) of the current target level."""
        return self._level

    def at_target(self) -> bool:
        """True once within ``ElevatorConstants.TOLERENCE_M`` of the commanded height."""
        if self._target_m is None:
            return False
        return abs(self.get_height_m() - self._target_m) <= EC.TOLERENCE_M

    def _go_to_height(self, height_m: float) -> None:
        self._target_m = self._clamp_height(height_m)
        self._motor1.set_control(
            self._motion_magic.with_position(self._height_to_rot(self._target_m))
        )

    def go_to_level(self, level: int) -> None:
        """Move to ``ElevatorConstants.LEVELS_M[level]`` (index is clamped to range)."""
        self._level = max(0, min(len(EC.LEVELS_M) - 1, level))
        self._go_to_height(EC.LEVELS_M[self._level])

    def next_level(self) -> None:
        """Go up one level (stays at the top level if already there)."""
        self.go_to_level(self._level + 1)

    def previous_level(self) -> None:
        """Go down one level (stays at the bottom level if already there)."""
        self.go_to_level(self._level - 1)

    def hold(self) -> None:
        """Stay on the current level by re-commanding its height.

        If nothing has been commanded yet, hold wherever the carriage is now.
        """
        if self._target_m is None:
            self._go_to_height(self.get_height_m())
        else:
            self._go_to_height(self._target_m)

    def stop(self) -> None:
        """Neutral output (brake mode holds the carriage passively)."""
        self._motor1.set_control(self._neutral)
