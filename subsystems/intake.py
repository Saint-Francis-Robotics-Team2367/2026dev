"""Single-motor intake subsystem (Phoenix 6 TalonFX, open-loop voltage)."""

import commands2
from phoenix6 import CANBus, configs, controls, hardware, signals

from constants import HardwareIds, IntakeConstants as IC


class Intake(commands2.Subsystem):
    def __init__(self) -> None:
        super().__init__()
        bus = CANBus(HardwareIds.CAN_BUS)
        self._motor = hardware.TalonFX(HardwareIds.INTAKE_MOTOR_CAN[0], bus)
        self._motor2 = hardware.TalonFX(HardwareIds.INTAKE_MOTOR_CAN[1], bus)
        
        cfg = configs.TalonFXConfiguration()
        cfg.motor_output.inverted = (
            signals.InvertedValue.CLOCKWISE_POSITIVE
            if IC.INVERTED[0]
            else signals.InvertedValue.COUNTER_CLOCKWISE_POSITIVE
        )
        cfg.motor_output.neutral_mode = signals.NeutralModeValue.BRAKE
        cfg.current_limits.stator_current_limit = IC.STATOR_LIMIT_A
        cfg.current_limits.stator_current_limit_enable = True
        cfg.current_limits.supply_current_limit = IC.SUPPLY_LIMIT_A
        cfg.current_limits.supply_current_limit_enable = True
        self._motor.configurator.apply(cfg)


        motor2_cfg = configs.TalonFXConfiguration()
        motor2_cfg.motor_output.inverted = (
            signals.InvertedValue.CLOCKWISE_POSITIVE
            if IC.INVERTED[1]
            else signals.InvertedValue.COUNTER_CLOCKWISE_POSITIVE
        )
        motor2_cfg.motor_output.neutral_mode = signals.NeutralModeValue.BRAKE
        motor2_cfg.current_limits.stator_current_limit = IC.STATOR_LIMIT_A
        motor2_cfg.current_limits.stator_current_limit_enable = True
        motor2_cfg.current_limits.supply_current_limit = IC.SUPPLY_LIMIT_A
        motor2_cfg.current_limits.supply_current_limit_enable = True
        self._motor2.configurator.apply(motor2_cfg)
        


        self._voltage = controls.VoltageOut(0.0)
        self._neutral = controls.NeutralOut()

    def set_speed(self, speed: float) -> None:
        """Spin at a fraction of ``IntakeConstants.RUN_VOLTS`` (``-1``..``1``)."""

        self._motor.set_control(self._voltage.with_output(speed * IC.RUN_VOLTS))
        self._motor2.set_control(self._voltage.with_output(speed * IC.RUN_VOLTS))

    def start(self) -> None:
        """Spin the intake at full ``IntakeConstants.RUN_VOLTS``."""

        self.set_speed(1.0)

        
    def stop(self) -> None:
        """Coast/brake to a stop (neutral output)."""
        self._motor.set_control(self._neutral)
        self._motor2.set_speed(self._neutral)
