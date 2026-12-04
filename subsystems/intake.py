"""Two-motor intake subsystem (Phoenix 6 TalonFX, open-loop voltage)."""

import commands2
from phoenix6 import CANBus, configs, controls, hardware, signals

from constants import HardwareIds, IntakeConstants as IC


class Intake(commands2.Subsystem):
    def __init__(self) -> None:
        super().__init__()
        bus = CANBus(HardwareIds.CAN_BUS)
        self._motors = [
            hardware.TalonFX(can_id, bus) for can_id in HardwareIds.INTAKE_MOTOR_CAN
        ]

        for motor, inverted in zip(self._motors, IC.INVERTED, strict=True):
            cfg = configs.TalonFXConfiguration()
            cfg.motor_output.inverted = (
                signals.InvertedValue.CLOCKWISE_POSITIVE
                if inverted
                else signals.InvertedValue.COUNTER_CLOCKWISE_POSITIVE
            )
            cfg.motor_output.neutral_mode = signals.NeutralModeValue.BRAKE
            cfg.current_limits.stator_current_limit = IC.STATOR_LIMIT_A
            cfg.current_limits.stator_current_limit_enable = True
            cfg.current_limits.supply_current_limit = IC.SUPPLY_LIMIT_A
            cfg.current_limits.supply_current_limit_enable = True
            motor.configurator.apply(cfg)

        self._voltage = controls.VoltageOut(0.0)
        self._neutral = controls.NeutralOut()

    def set_speed(self, speed: float) -> None:
        """Spin both motors at a fraction of ``IntakeConstants.RUN_VOLTS`` (``-1``..``1``)."""
        output = self._voltage.with_output(speed * IC.RUN_VOLTS)
        for motor in self._motors:
            motor.set_control(output)

    def start(self) -> None:
        """Spin the intake at full ``IntakeConstants.RUN_VOLTS``."""
        self.set_speed(1.0)

    def stop(self) -> None:
        """Coast/brake both motors to a stop (neutral output)."""
        for motor in self._motors:
            motor.set_control(self._neutral)
