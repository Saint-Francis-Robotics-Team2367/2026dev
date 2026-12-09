# Robot quickstart: deploy, switch CAN to classic, run from the Driver Station

Short path for putting the code on the robot (Pi 5 + CAN hat, community SystemCore image) and
spinning the motors. Background and troubleshooting: [pi5-canhat-bench.md](pi5-canhat-bench.md).

Assumes `ssh robot` works (host `robot.local`, user `systemcore`) and the devices are on 26.70.x
firmware. `HardwareIds.CAN_BUS` in `constants.py` must be `"can_s0"`.

## 1. Deploy (laptop)

```bash
rm -rf logs         # local sim .hoot logs would be uploaded otherwise
robotpy deploy      # uploads the code and restarts the robot program
```

## 2. CAN is classic at boot (one-time setup, already done on this robot)

The image configures each CAN bus at boot from `/etc/can_bus_mode`, and defaults the Waveshare HAT's
`can_s0` to CAN FD, which goes bus-off here. This robot has `can_s0=classic 1000000` in that file, so
`can_s0` comes up classic 1 Mbps before the robot code starts, and `limelight_canbuswatchdog` (which
bounced the interface) is disabled. On a fresh image, set it up once:

```bash
ssh robot 'echo "can_s0=classic 1000000" | sudo tee /etc/can_bus_mode && sudo systemctl disable --now limelight_canbuswatchdog.service && sudo reboot'
```

Check after boot: `ip -details link show can_s0` shows no `<FD` and `state ERROR-ACTIVE`, bitrate
1000000. `scripts/can_classic.sh` still switches a running robot by hand (until the next boot) if the
file is missing. To undo: delete the file, `sudo systemctl enable limelight_canbuswatchdog.service`,
reboot.

## 3. Robot dashboard and logs (laptop)

The robot serves a web dashboard over HTTP, reachable from any browser on the same wired or Wi-Fi
network as the robot (try `http://robot.local`). It has a **Robot Program Log** card that streams
what the robot program prints. It reads "Waiting for output from the robot program..." until the
program prints something, so restart the robot code with the page open to see the startup lines.

Robot output is visible in three places:

| Where | How |
|---|---|
| Robot dashboard | **Robot Program Log** card, in the browser |
| Terminal | `ssh robot journalctl -u robot.service -f` (full history, includes tracebacks and Phoenix errors) |
| Driver Station console | Same `[robot]` / `[spin]` lines, sent through `dslog.log` (not yet confirmed on this DS) |

All our lines start with a tag: `[robot]` for lifecycle and Driver Station state, `[spin]` for the
motor test. Add your own with `from dslog import log` and `log("...")`; it prints to stdout and the
DS console, so it shows up everywhere above.

After a deploy or restart you should see `[robot] code started`, then `[robot] disabled`. The
`deploy-info` line in the journal shows which commit is running; check it is the one you just
deployed.

## 4. Driver Station

1. Open the 2027 Driver Station on the laptop and connect it to the robot (same network as
   `robot.local`).
2. Wait for `[robot] DS attached=True ...` in the log.
3. Select **Utility** (2027's name for Test mode) and **Enable**.
4. Stand clear. The motors spin one at a time (4 drive, then 4 steer), 2 s each at 1.5 V. The log
   shows `[spin] (n/8) ...` lines, then an `OK`/`FAIL` line per motor.
5. **Disable** when done. Leave Utility and re-enter it to rerun.

Teleop drives from the **Fether** iPhone app, which also replaces the Driver Station: with
**Act as Driver Station** on (the default), Enable on the phone enables the robot in Teleop. Close the
official Driver Station first; the robot listens to one at a time. In the app, set a Custom host to the
robot's address on the same network. The sticks read zero unless the phone is connected, enabled and
heard from in the last 250 ms, and the robot disables itself 125 ms after the phone's control packets
stop. Hold phone button 1 (A) to align to the target tag. If it won't drive, the phone's Log tab shows
one `[drive]` line saying why. Drive speed
is capped at 1 m/s and a quarter turn per second (`DriveConstants`) until module directions are
checked on the floor.
