"""Single-motor cascading elevator with through-bore CANcoder + Motion Magic.

Closed-loop height control: set a carriage height (meters) or a preset level index.
The Talon follows a Motion Magic profile to that drum position and holds there.
"""

import commands2
from phoenix6 import CANBus, configs, controls, hardware, signals

from constants import ElevatorConstants as EC
from constants import HardwareIds


class Elevator(commands2.Subsystem):
    def __init__(self) -> None:
        super().__init__()
        bus = CANBus(HardwareIds.CAN_BUS)
        self._motor = hardware.TalonFX(HardwareIds.ELEVATOR_MOTOR_CAN, bus)
        self._encoder = hardware.CANcoder(HardwareIds.ELEVATOR_ENCODER_CAN, bus)

        encoder_cfg = configs.CANcoderConfiguration()
        encoder_cfg.magnet_sensor.magnet_offset = EC.ENCODER_OFFSET_ROT
        self._encoder.configurator.apply(encoder_cfg)

        cfg = configs.TalonFXConfiguration()
        cfg.motor_output.inverted = (
            signals.InvertedValue.CLOCKWISE_POSITIVE
            if EC.INVERTED
            else signals.InvertedValue.COUNTER_CLOCKWISE_POSITIVE
        )
        cfg.motor_output.neutral_mode = signals.NeutralModeValue.BRAKE
        # Through-bore on the drum: mechanism unit = drum rotations (no wrap).
        cfg.feedback.feedback_sensor_source = (
            signals.FeedbackSensorSourceValue.REMOTE_CANCODER
        )
        cfg.feedback.feedback_remote_sensor_id = HardwareIds.ELEVATOR_ENCODER_CAN
        cfg.feedback.rotor_to_sensor_ratio = EC.GEAR_RATIO
        cfg.feedback.sensor_to_mechanism_ratio = 1.0
        cfg.slot0.k_p = EC.KP
        cfg.slot0.k_d = EC.KD
        cfg.slot0.k_g = EC.KG
        cfg.slot0.gravity_type = signals.GravityTypeValue.ELEVATOR_STATIC
        cfg.motion_magic.motion_magic_cruise_velocity = EC.MM_CRUISE_ROT_PER_S
        cfg.motion_magic.motion_magic_acceleration = EC.MM_ACCEL_ROT_PER_S2
        cfg.current_limits.stator_current_limit = EC.STATOR_LIMIT_A
        cfg.current_limits.stator_current_limit_enable = True
        cfg.current_limits.supply_current_limit = EC.SUPPLY_LIMIT_A
        cfg.current_limits.supply_current_limit_enable = True

        cfg.software_limit_switch.forward_soft_limit_enable = True
        cfg.software_limit_switch.forward_soft_limit_threshold = (
            self._meters_to_drum_rot(EC.MAX_HEIGHT_M)
        )
        cfg.software_limit_switch.reverse_soft_limit_enable = True
        cfg.software_limit_switch.reverse_soft_limit_threshold = (
            self._meters_to_drum_rot(EC.MIN_HEIGHT_M)
        )
        self._motor.configurator.apply(cfg)

        self._position = self._motor.get_position()
        self._motion = controls.MotionMagicVoltage(0.0, enable_foc=EC.USE_FOC)
        self._goal_m = self.get_height_m()
        self._level_index = self._nearest_level_index(self._goal_m)

    @staticmethod
    def _meters_to_drum_rot(height_m: float) -> float:
        """Carriage meters → drum rotations (Talon mechanism units)."""
        return height_m / EC.METERS_PER_DRUM_ROT

    @staticmethod
    def _clamp_height(height_m: float) -> float:
        return max(EC.MIN_HEIGHT_M, min(EC.MAX_HEIGHT_M, height_m))

    @staticmethod
    def _nearest_level_index(height_m: float) -> int:
        return min(
            range(len(EC.LEVELS_M)),
            key=lambda i: abs(EC.LEVELS_M[i] - height_m),
        )

    def get_height_m(self) -> float:
        """Carriage height in meters from the through-bore (drum) reading."""
        self._position.refresh()
        return self._position.value * EC.METERS_PER_DRUM_ROT

    def get_goal_m(self) -> float:
        """Last commanded carriage height (meters)."""
        return self._goal_m

    def get_level_index(self) -> int:
        """Index into ``ElevatorConstants.LEVELS_M`` for the last level command."""
        return self._level_index

    def at_goal(self) -> bool:
        """True when the carriage is within ``TOLERANCE_M`` of the goal height."""
        return abs(self.get_height_m() - self._goal_m) <= EC.TOLERANCE_M

    def set_height_m(self, height_m: float) -> None:
        """Motion Magic to a carriage height (meters); clamps to soft-limit travel."""
        self._goal_m = self._clamp_height(height_m)
        self._motor.set_control(
            self._motion.with_position(self._meters_to_drum_rot(self._goal_m))
        )

    def go_to_level(self, level_index: int) -> None:
        """Motion Magic to a preset level in ``ElevatorConstants.LEVELS_M``."""
        max_i = len(EC.LEVELS_M) - 1
        self._level_index = max(0, min(max_i, level_index))
        self.set_height_m(EC.LEVELS_M[self._level_index])

    def next_level(self) -> None:
        """Step one preset level higher (no-op at the top)."""
        self.go_to_level(self._level_index + 1)

    def previous_level(self) -> None:
        """Step one preset level lower (no-op at stow)."""
        self.go_to_level(self._level_index - 1)

    def hold(self) -> None:
        """Re-issue Motion Magic to the current goal so the cascade stays put."""
        self.set_height_m(self._goal_m)
