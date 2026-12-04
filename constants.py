"""Robot-wide constants: swerve geometry, kinematics, limits, and controls.

All values are documented PLACEHOLDERS (MK4i-style module) chosen so simulation
behaves sensibly. Replace with measured / tuned numbers for the real robot.
Units follow the WPILib standard: meters, radians, seconds (so speeds are m/s
and rad/s).
"""

import math

from robotpy_fields import FieldId
from wpimath import Rotation3d, SwerveDrive4Kinematics, Transform3d, Translation2d


class DriveConstants:
    """Chassis geometry, kinematics, and speed limits."""

    # Distance between the centers of the left and right wheels, and between the
    # front and back wheels. Assumed square here — measure the real robot.
    TRACK_WIDTH_M = 0.5
    WHEEL_BASE_M = 0.5

    _HALF_TRACK = TRACK_WIDTH_M / 2
    _HALF_BASE = WHEEL_BASE_M / 2

    # Module locations relative to robot center. WPILib convention: +x forward,
    # +y to the left. Order used everywhere below: FL, FR, BL, BR.
    FRONT_LEFT_LOCATION = Translation2d(_HALF_BASE, _HALF_TRACK)
    FRONT_RIGHT_LOCATION = Translation2d(_HALF_BASE, -_HALF_TRACK)
    BACK_LEFT_LOCATION = Translation2d(-_HALF_BASE, _HALF_TRACK)
    BACK_RIGHT_LOCATION = Translation2d(-_HALF_BASE, -_HALF_TRACK)

    KINEMATICS = SwerveDrive4Kinematics(
        FRONT_LEFT_LOCATION,
        FRONT_RIGHT_LOCATION,
        BACK_LEFT_LOCATION,
        BACK_RIGHT_LOCATION,
    )

    # Max attainable module wheel speed; used to desaturate wheel velocities.
    MAX_SPEED_MPS = 4.5
    # Max chassis rotation rate (one full rotation per second).
    MAX_ANGULAR_SPEED_RPS = 2 * math.pi


class ModuleConstants:
    """Per-module hardware: Kraken X60 drive + steer TalonFX, CANcoder on the steer axis.

    Gains are Phoenix 6 units in *mechanism* rotations (the Talon applies the gear
    ratio via SensorToMechanismRatio / RotorToSensorRatio): drive in wheel rotations,
    steer in module rotations. Starting points that behave in simulation — tune on
    the real robot. Per-module wiring (IDs, drive inversion, encoder offsets) lives in
    ``HardwareIds``.
    """

    WHEEL_DIAMETER_M = 0.1016  # 4 in
    WHEEL_CIRCUMFERENCE_M = math.pi * WHEEL_DIAMETER_M
    # MK4i L2 drive reduction (motor rotations per wheel rotation).
    DRIVE_GEAR_RATIO = 6.75
    # MK4i steering reduction. Bench-measured 21.4-21.5 motor rot per module rot.
    TURN_GEAR_RATIO = 150.0 / 7.0

    # Drive velocity loop (VelocityVoltage), volts per wheel rotation/s.
    # Kraken X60 free speed ~100 rotor rps at 12 V -> ~0.12 V/rotor-rps, times the ratio.
    DRIVE_KS = 0.0
    DRIVE_KV = 0.12 * DRIVE_GEAR_RATIO
    DRIVE_KP = 0.5
    # Steer position loop (PositionVoltage, continuous wrap), volts per module rotation.
    STEER_KP = 60.0
    STEER_KD = 0.5

    # Bench-confirmed: with the factory (CCW-positive) setting, +V on every steer motor
    # turns its CANcoder negative, so steer must be clockwise-positive to match the
    # sensor. Also what the 2026 robot had saved on all four steer Talons.
    STEER_INVERTED = True
    # Field-oriented control (FOC) is a Phoenix Pro-licensed feature; leave off unless the
    # motors are licensed.
    USE_FOC = False
    # Current limits from the 2026 robot's saved configs (bench/config_backup.json).
    DRIVE_STATOR_LIMIT_A = 80.0
    DRIVE_SUPPLY_LIMIT_A = 40.0
    STEER_STATOR_LIMIT_A = 55.0
    STEER_SUPPLY_LIMIT_A = 20.0

    # Simulation-only mechanism inertias (kg*m^2) for the DCMotorSim physics model.
    DRIVE_SIM_MOI = 0.025
    STEER_SIM_MOI = 0.004


class IntakeConstants:

    RUN_VOLTS = 6.0
    STATOR_LIMIT_A = 40.0
    SUPPLY_LIMIT_A = 20.0
    INVERTED = (False, True)


class ElevatorConstants:
    """Cascading elevator: Kraken X60 + drum winch, closed-loop on drum position.

    All values are PLACEHOLDERS -- measure/tune on the real mechanism. Units: meters,
    seconds, drum rotations. Phoenix gains are volts per *drum* rotation (the Talon
    applies ``GEAR_RATIO`` via SensorToMechanismRatio).
    """

    # Open-loop (manual) drive.
    RUN_VOLTS = 6.0
    STATOR_LIMIT_A = 60.0
    SUPPLY_LIMIT_A = 40.0
    INVERTED = False
    USE_FOC = False

    # Geometry: drum_rot = (height / CASCADE_RATIO) / (2*pi*DRUM_RADIUS_M).
    GEAR_RATIO = 9.0  # motor rotations per drum rotation
    DRUM_RADIUS_M = 0.02
    CASCADE_RATIO = 3.0  # carriage travel per unit of rope wound on the drum

    # Travel limits and discrete levels. The elevator is assumed to start stowed at
    # MIN_HEIGHT_M (the Talon position is zeroed there at boot).
    MIN_HEIGHT_M = 0.0
    MAX_HEIGHT_M = 1.5
    LEVEL_HEIGHTS_M = (0.0, 0.5, 1.0, 1.5)

    # "At goal" tolerances.
    GOAL_TOLERANCE_M = 0.02
    VELOCITY_TOLERANCE_MPS = 0.02

    # Motion profile (trapezoidal) and control-loop period.
    MAX_VELOCITY_MPS = 1.0
    MAX_ACCELERATION_MPS2 = 3.0
    LOOP_PERIOD_S = 0.02

    # Talon slot 0 (PositionVoltage + velocity feedforward).
    KP = 40.0
    KD = 0.0
    KS = 0.0
    KV = 0.12 * GEAR_RATIO  # V per drum rotation/s (Kraken ~0.12 V per rotor rps)
    KG = 0.3  # volts, constant gravity compensation (ELEVATOR_STATIC)

    # Simulation-only inertia reflected to the drum (kg*m^2) for DCMotorSim.
    SIM_MOI = 0.004


class HardwareIds:
    """CAN wiring in one place. Order everywhere: FL, FR, BL, BR.

    Bench-identified modules (steer, drive, CANcoder): A = (1, 2, 3), B = (5, 4, 6),
    C = (7, 8, 9), D = (11, 10, 12). The corner assignment below is PROVISIONAL
    (A/B left, C/D right, inferred from drive inversion) until confirmed on the robot.
    """

    # "" = the platform default bus (can_s2 on SystemCore, any CANivore on Windows).
    # "can_s0" is the CAN hat on the community SystemCore image; use the CANivore's
    # name (as shown in Phoenix Tuner X) if the drivetrain lives on one instead.
    CAN_BUS = "can_s0"
    #                 FL(A)  FR(C)  BL(B)  BR(D)
    DRIVE_MOTOR_CAN = (2, 8, 4, 10)
    TURN_MOTOR_CAN = (1, 7, 5, 11)
    TURN_ENCODER_CAN = (3, 9, 6, 12)
    # True = clockwise-positive. From the 2026 robot's saved configs (sensors can't
    # tell which way is "forward") -- verify with the first drive test.
    DRIVE_INVERTED = (False, True, False, True)
    # CANcoder magnet offsets (rotations) so each module reads 0 pointing straight
    # forward. These are the offsets the 2026 robot had saved on each CANcoder; the
    # robot code writes them back at startup, so they must stay correct here.
    TURN_ENCODER_OFFSETS_ROT = (
        -0.197021484375,
        -0.165283203125,
        -0.3271484375,
        -0.299072265625,
    )
    INTAKE_MOTOR_CAN = (13, 14)
    # PLACEHOLDER: confirm against the real wiring (IDs 1-14 are already used).
    ELEVATOR_MOTOR_CAN = 15


class DebugConstants:
    """Bring-up spin test (Utility mode in the Driver Station)."""

    SPIN_VOLTS = 1.5
    SPIN_SECONDS = 2.0  # per motor
    MIN_SPIN_RPS = 0.05  # mechanism speed that counts as "it spun"
    LOG_PERIOD_S = 1.0


class AlignConstants:
    """Hold-A "drive to 1 m in front of an AprilTag" (commands/align.py).

    Tag poses come from the WPILib field layout in the blue-origin field frame; the
    QuestNav headset must be set up with the same layout or the robot parks offset.
    """

    # Swap for the 2027 game's layout after kickoff.
    FIELD = FieldId.FRC_2026_REBUILT_WELDED
    # PLACEHOLDER: tag 26 is on the blue hub, facing the blue alliance wall.
    TARGET_TAG_ID = 26
    # Robot center to tag face, straight out along the tag's normal.
    STANDOFF_M = 1.0

    # PLACEHOLDER gains (P-only): m/s per m of error, rad/s per rad of error.
    TRANSLATION_KP = 3.0
    HEADING_KP = 4.0
    # "Aligned" once within these (reported to telemetry; the command keeps holding).
    POSITION_TOLERANCE_M = 0.03
    HEADING_TOLERANCE_RAD = math.radians(2)

    # Speed caps while aligning. Full robot limits for now -- lower these for a
    # first hardware test with untuned gains.
    MAX_SPEED_MPS = DriveConstants.MAX_SPEED_MPS
    MAX_ANGULAR_SPEED_RPS = DriveConstants.MAX_ANGULAR_SPEED_RPS


class OIConstants:
    """Operator interface (driver controls)."""

    DRIVER_CONTROLLER_PORT = 0
    # Ignore small joystick noise near center.
    DEADBAND = 0.1


class QuestNavConstants:
    """Meta Quest headset running QuestNav (VIO + on-headset AprilTag correction)."""

    # QuestNav app version this code was written against; a mismatch with the
    # headset logs a warning. Set to None to silence it (e.g. while testing builds).
    EXPECTED_APP_VERSION: str | None = "2026-3.0.0-beta"

    # Headset pose relative to robot center (+x forward, +y left, +z up). PLACEHOLDER
    # -- measure the real mount; yaw matters most (a backwards-facing headset is
    # Rotation3d(0, 0, math.pi)).
    ROBOT_TO_QUEST = Transform3d(0.3, 0.0, 0.5, Rotation3d())

    # Pose-estimator trust in QuestNav (x m, y m, heading rad); smaller = more trust.
    # QuestNav's recommended starting point: 2 cm, 2 cm, 5 degrees.
    STD_DEVS = (0.02, 0.02, math.radians(5))
