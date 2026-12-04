#I would create a file called Intake.py. 
# I would create a function for it to be able to have fuctionality. 
# We would add the motors CAN id and its speed we want into constant.py In robocontainer.py, 
# create the intake and bind a button to it to make a function. 
"""Single-motor intake subsystem (Phoenix 6 TalonFX, open-loop voltage)."""

import commands2
from phoenix6 import CANBus, configs, controls, hardware, signals

from constants import HardwareIds, INTAKE_CONSTANTS as IC


class Intake(commands2.Subsystem):
    def __init__(self) -> None:
        super().__init__()
        bus = CANBus(HardwareIds.CAN_BUS)
        self._motor = hardware.TalonFX(HardwarickeIds.INTAKE_MOTOR_CAN, bus)

        bottom_motor_cfg = configs.TalonFXConfiguration()
        bottom_motor_cfg.motor_output.inverted = (
            signals.InvertedValue.CLOCKWISE_POSITIVE
            if IC.INVERTED
            else signals.InvertedValue.COUNTER_CLOCKWISE_POSITIVE
        )
        bottom_motor_cfg.motor_output.neutral_mode = signals.NeutralModeValue.BRAKE
        bottom_motor_cfg.current_limits.stator_current_limit = IC.STATOR_LIMIT_A
        bottom_motor_cfg.current_limits.stator_current_limit_enable = True
        bottom_motor_cfg.current_limits.supply_current_limit = IC.SUPPLY_LIMIT_A
        bottom_motor_cfg.current_limits.supply_current_limit_enable = True
        self._motor.configurator.apply(cfg)

        

        
        
        self._voltage = controls.VoltageOut(0.0)
        self._neutral = controls.NeutralOut()

    def set_speed(self, speed: float) -> None:
        """Spin at a fraction of ``IntakeConstants.RUN_VOLTS`` (``-1``..``1``)."""
        self._motor.set_control(self._voltage.with_output(speed * IC.RUN_VOLTS))``

    def start(self) -> None:
        """Spin the intake at full ``IntakeConstants.RUN_VOLTS``."""
        self.set_speed(1.0)

    def stop(self) -> None:
        """Coast/brake to a stop (neutral output)."""
        self._motor.set_control(self._neutral)
