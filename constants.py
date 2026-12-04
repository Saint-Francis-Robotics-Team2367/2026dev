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
    # PLACEHOLDER: free CAN ids past the swerve modules (1-12). Confirm on the robot.
    # Order: left, right (both run the same open-loop voltage command).
    INTAKE_MOTOR_CAN = (13, 14)
    # PLACEHOLDER: free CAN ids past the intake. Confirm on the robot.
    ELEVATOR_MOTOR_CAN = 15
    # Through-bore CANcoder on the elevator drum / output shaft.
    ELEVATOR_ENCODER_CAN = 16


class IntakeConstants:
    """Two-motor intake (commands/intake.py, subsystems/intake.py)."""

    # Voltage at speed = 1.0 (and the default for StartIntake). PLACEHOLDER.
    RUN_VOLTS = 6.0
    # Current limits: start conservative until the real motors are known.
    STATOR_LIMIT_A = 40.0
    SUPPLY_LIMIT_A = 20.0
    # True = clockwise-positive, per motor (left, right). One side is often flipped
    # so both rollers pull inward; confirm on the robot.
    INVERTED = (False, True)


class ElevatorConstants:
    """Single-motor cascading elevator with through-bore CANcoder feedback.

    Mechanism unit = drum rotations from the remote CANcoder. Carriage height is
    drum travel times ``CASCADE_RATIO`` (2-stage cascade → carriage moves 2× stage).
    Preset ``LEVELS_M`` are the automatic scoring/stow heights (meters).
    """

    STATOR_LIMIT_A = 40.0
    SUPPLY_LIMIT_A = 20.0
    INVERTED = False
    # Field-oriented control needs Phoenix Pro; leave off unless licensed.
    USE_FOC = False

    # Motor rotations per through-bore (drum) rotation. PLACEHOLDER.
    GEAR_RATIO = 20.0
    # CANcoder magnet offset (rotations) so bottom hard-stop reads ~0. PLACEHOLDER.
    ENCODER_OFFSET_ROT = 0.0

    # Sprocket / drum that winds the cascade string. PLACEHOLDER.
    DRUM_DIAMETER_M = 0.05
    DRUM_CIRCUMFERENCE_M = math.pi * DRUM_DIAMETER_M
    # 2.0 = two-stage cascade (carriage rises 2× first-stage rise).
    CASCADE_RATIO = 2.0
    # Carriage meters per drum rotation.
    METERS_PER_DRUM_ROT = DRUM_CIRCUMFERENCE_M * CASCADE_RATIO

    # Soft-limit travel in carriage meters.
    MIN_HEIGHT_M = 0.0
    MAX_HEIGHT_M = 1.2  # PLACEHOLDER

    # Automatic levels (carriage meters). Index 0 = stow/bottom; raise index to go up.
    # PLACEHOLDER heights — measure on the real robot.
    LEVELS_M = (0.0, 0.35, 0.70, 1.05)

    # How close (m) counts as "at the goal height".
    TOLERANCE_M = 0.02

    # Motion Magic (mechanism = drum rotations / s and / s^2). PLACEHOLDERS.
    MM_CRUISE_ROT_PER_S = 4.0
    MM_ACCEL_ROT_PER_S2 = 8.0
    # Slot0: volts per drum-rotation error / gravity. PLACEHOLDERS — tune on robot.
    KP = 24.0
    KD = 0.0
    KG = 0.0  # gravity feedforward (volts); increase if the cascade sags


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
