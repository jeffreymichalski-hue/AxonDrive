# AxonDrive Test Writer's Manual

*For engineers writing moves and tests directly in JSON. AxonDrive 0.8.100.*

AxonDrive runs **tests**, which are sequences of **primitives** and **moves**, against one or more
EtherCAT actuator nodes. Both tests and moves are plain JSON files in the project directory, so
they can be written, versioned and reviewed without the GUI. This manual describes the files the
engine reads and writes, their units and semantics, and how a test executes.

## 1. Files and folders

```
<axondrive>/
  moves/          mR_B001.json, mR_B002.json ...   one Move per file, named <move_id>.json
  tests/          tR_B001.json, tR_B002.json ...   one Test per file, named <test_id>.json
  nodes.json                                 per-node calibration written by find_center
  test_results/   20261127_093012_SN0042_017_PASSED/    one folder per run (0.8.97; _PASSED / _FAILED appended when it ends, 0.8.99), every file in it <start stamp>_<serial>_<what>_<run no>.<ext>:
                    ..._report_017.csv, .json           the report
                    ..._status_log_017.txt              the status log as it stands when the run ends
                    ..._ML_001_monitor_017.csv ...      the 400 Hz telemetry of every motor for the whole run
                    ..._report_analysis_017.json        the tracking-error analysis of those recordings (0.8.100)
                    ..._imu_monitor_017.ulg, .csv       every IMU sample of the run
                    ..._find_home_all_track_017.csv     the tracks the test's imu_track_save steps name (<label>_track)
                  the run number counts every run on the computer (run_counter.txt); the test id stands in for a serial the test does not ask for.
                  (axddata/ and imu_data/ hold the reports and IMU logs of earlier versions.)

  monitor_data/   CSV exports of the 400 Hz telemetry history
  status_logs/    saved Status Log text
```

The GUI's **Refresh** button on the Test page re-reads `moves/` and `tests/`, so files edited by
hand are picked up without restarting. Ids must match file names: `moves/mR_B004.json` must contain
`"move_id": "mR_B004"`. The GUI allocates ids `mNNN` and `tNNN` but any string without spaces works.

## 2. Units and the center convention

| Quantity | Rotary actuator | Linear actuator |
|---|---|---|
| position, limits, target, amplitude, tolerance | degrees at the output | mm |
| speed | deg/s | mm/s |
| acceleration | deg/s² | mm/s² |
| Kp | N·m per rad (firmware units) | N per m |
| Kd | N·m·s per rad | N·s per m |
| torque, feed-forward | N·m at the output | N |
| time | seconds | seconds |

The **Units** button in the top row shows deg or rad on a rotary node and mm or in on a linear node; it
changes what the operator types and reads (Move page, Limits page, Monitor plots, the position readout on the banner) and
is remembered per type. Move files are always degrees (rotary) or mm (linear) and reports are always
degrees or mm from center, whatever the display setting.

## Actuator specifications

AxonDrive carries the published specification of each actuator family (`src/motion.py`, `SPECS`): the
RB430 rotary (845-000097: Harmonic Drive 80:1, Kt 0.049 N m/A, no-load 8.5 rad/s, 96 N m peak,
34.6 A peak, 200 deg range) and the PB320 linear (845-000096: Eichenberger FGR 10x2, 3141.59 rad/m,
Kt 0.052 N m/A, no-load 0.23 m/s, 4000 N peak, 30 A peak, 69.1 mm working / 74.1 mm absolute stroke).
The spec is selected from the firmware's `actuator_type` string at Select and drives: the Limits page
defaults and its upper bounds (Apply refuses a value above the no-load speed, peak effort, peak current
or absolute travel), the calculator model, a new move's default limits (half the travel minus a
margin), checks C-14 to C-16, and the find_center guard: a search that travels more than 110 % of the
absolute travel without a stop, or finds a travel larger than that, fails and disables the drive.

AxonDrive detects the actuator type from the names the firmware publishes (rotary fields carry
`rad`/`radps`/`nm`, linear fields `m`/`mps`/`n`), and a move written for one type is refused on
the other (`move L02 is for a linear actuator; node 1 is rotary`). Linear moves use mm, mm/s, N,
N/m; the find_center / home parameters (`fast`, `slow`, `speed`, `tolerance`) are in mm and mm/s on
a linear node. Reports use the node's units from its center.

**All motors, mixed view.** On the Move page the All motors box runs every manual move (jog, sine,
step, ramp, sweep) on every enabled motor at once, the other motors moving the same percentage of
their travel as the active one. On the Monitor the All motors tab overlays the selected
signals from every motor, one band per motor and signal, each on its own bus clock.

**Several buses.** With more than one NIC ticked on the Connect page, each gets its own EtherCAT
master. The Select page lists every Axon on every bus; the ticked ones are numbered node 1, 2, 3 ...
in list order across the buses, and each gets a tab. A move's or step's `node` is that number, so a
test can mix motors on different NICs (and different types) freely; a `parallel` test runs each
node's list on its own bus at the same time. The Enable page lists every selected motor with
per-motor and all-motor Enable, Disable and Fault reset.

**Motor numbers, names and the system configuration.** At Connect every Axon found gets a motor
number in bus order: `ML_###` for a linear, `MR_###` for a rotary, with ### counting across both
types (three motors are 001, 002, 003). The number is the default name; a name can be typed on the
Connect page (Apply names) and then appears on every tab, table and dropdown in place of the NIC.
A configuration file stores the names, each motor's Limits page values and its
Move page settings per move kind. The application starts blank every time - the discovery ids and
the specification defaults - and loads a file only when one is picked from the Connect page's
dropdown of `systems/`; a file is accepted only when its motors match the discovery (count, order,
type), else an error says what differs and the discovery numbers and names stand. Save system
config writes back to the loaded file, or asks for a name under `systems/` for a new one.
`templates/systemcfg.json` is the blank, read-only template and is never written to. The Limits and Move pages have one tab per motor; the showing tab
is the motor the values belong to. Any change enables Save System Config, which checks the Move page
values first and lists what fails rather than storing a bad setting.

**Coupled motors.** Motors that are mechanically linked are put in a coupled group on the Select
page (click the COUPLED column: A, B, C; a group is one actuator type) and the group is saved in the
system configuration with a skew limit (default 5 mm or 5 deg; Move page strip under the coupling bar, and the Limits page). A group's members always move
together on the Move page's manual moves, and a `coupled_move` test step runs a saved move on the
whole group: the step's node names the group, the group's leader (its first member) runs the move,
and the others mirror the leader's targets every 5 ms. Each follower has two settings of its own,
edited on the Move page while a group member is the active motor and kept by Save System Config:
*position delta* (mm or deg), a constant difference the follower holds ahead of the leader measured
from each motor's center (approached at the move's speed, never stepped), and *time delta / phase*
(s), how long after the leader the follower repeats each target, which is what shifts a sine or a
sweep between the two. A sine or sweep move also carries its own `phase_s` (the Move page's Phase field, live only for a sine or sweep on a coupled motor): when non-zero it replaces the group's configured phase for that move. The strip with the skew limit, delta and phase sits directly under the coupling bar at the top of the Move page. The bar under the Move page heading shows the coupling state: grey when the system has no coupled motors, green while the groups are active, yellow when it is clicked off - then every member is driven, homed, enabled and tested as an independent motor and the skew guard is off, which is for freeing a jammed mechanism, not for normal use. Check
and Test on the Move page act on every member: Check runs the move against each member's limits and
travel, and Test runs it as a coupled move. Find Home on a member homes the whole group together: every member searches for its own stops at the same time on the same speeds (members of a linked mechanism push into the shared stop together; separate actuators find their own), and a member that fails takes the group down. Go Home returns the leader to its center while the followers mirror it to their centers plus their delta. Find Home All and Go Home All treat a group the same way. Enable, Disable and Fault reset act on the whole group when any member is the active motor, and an `enable` or `disable` step on a member node does the same (an enable that fails on one member disables the others again, so a group is never half enabled). Once every member is enabled the group is *armed*; from then on a
member that leaves operation-enabled (fault, Disable, E-stop, link lost) takes the rest down with
it, and an unintended skew between members (the difference of their tracking errors, so delta and phase do not count) beyond the skew limit disables them all - in a test the step fails
with the reason, on the bench a dialog says which two drifted and by how much.

**Multi-motor tests and synchronization.** Steps address motors by node number across the buses.
Two strategies keep motors in step:

1. *Checkpoints (barriers)* in a `parallel` test. Each node has its own list; a `sync` step with a
   label is a barrier: the node waits there until every node that has a `sync` with that label has
   arrived, then all leave together (the report records the spread and who arrived first). A node
   that never arrives fails the step after `timeout_s`. Use this when the motors run different
   sequences but must meet at known points - "both at home before the lift", "lift done before the
   reach".
2. *One clock* in a `timed` test. Every step has `start_s` from the test start and the engine starts
   it at that offset on its bus, so the motors follow one schedule; a `sync` step there is a
   timestamped checkpoint and records how late it actually started. Use this when the motion is a
   choreography - a step on one motor 0.5 s into a sine on another.

The engine feeds every bus's deadman for the whole run, and the per-step results carry each node's
start and end times so the two strategies can be checked from the report.

**Positions in a move are relative to the node's center**, the midpoint between the two mechanical
end stops. The center is found by a `find_center` move (or primitive) and stored in `nodes.json`;
until it exists, ramps and sweeps refuse to run with `node N has no center: run find_center first`.
Steps, sines, holds and dwells do not need it. A move's `plus_limit` / `minus_limit` are the
distances it may travel from center in each direction; the engine clamps every target to them.

For reference, 270 deg/min is 4.5 deg/s, and the RB430's gear ratio is 80, so 1 deg/s at the
output is 1.4 rad/s at the motor.

## 3. Move file

```json
{
  "move_id": "mR_B004",
  "name": "Ramp to +30 deg from center at 270 deg/min",
  "kind": "ramp",
  "motor_type": "rotary",
  "units": "deg",
  "node": 1,
  "plus_limit": 80.0,
  "minus_limit": 80.0,
  "target": 30.0,
  "amplitude": 5.0,
  "speed": 4.5,
  "accel": 10.0,
  "period_s": 4.0,
  "duration_s": 2.0,
  "kp": 150.0,
  "kd": 1.25,
  "ff_torque_nm": 0.0,
  "gravity_nm": 0.0,
  "gravity_zero_deg": 0.0,
  "completion": "timed",
  "timeout_s": 30.0,
  "tolerance": 1.5,
  "notes": ""
}
```

### 3.1 Fields

| Field | Type | Meaning |
|---|---|---|
| `move_id` | string | Unique id; equals the file name stem |
| `name` | string | Short human name shown in lists |
| `kind` | enum | `hold`, `step`, `ramp`, `sine`, `sweep`, `find_center`, `dwell` (see 3.2) |
| `motor_type` | enum | `rotary` or `linear`; selects the units above |
| `units` | string | `deg` or `mm`; informational, derived from `motor_type` |
| `node` | int | ECAT node number the move is written for (1 = first slave) |
| `plus_limit`, `minus_limit` | number ≥ 0 | Allowed travel from center in each direction |
| `target` | number | `ramp` only: destination relative to center; must be within the limits |
| `amplitude` | number | `step`: size of the step; `sine`: half the swing |
| `speed` | number > 0 | `ramp`, `sweep`, `find_center`: target speed |
| `accel` | number > 0 | `ramp`: acceleration limit for the trapezoidal profile |
| `period_s` | number > 0 | `sine`: period |
| `duration_s` | number | `dwell`: how long |
| `kp`, `kd` | number ≥ 0 | Impedance gains sent with the move |
| `ff_torque_nm` | number | Constant feed-forward torque sent as the effort command |
| `gravity_nm` | number | m·g·r of a hanging load: torque when the load arm is horizontal |
| `gravity_zero_deg` | number | Angle from center at which the load hangs straight down |
| `completion` | enum | `timed` or `continuous` (see 3.3) |
| `timeout_s` | number > 0 | `timed`: time allowed; `continuous`: run time |
| `tolerance` | number > 0 | `timed`: how close counts as arrived |
| `notes` | string | Free text |

Unknown fields are ignored on load; missing fields take the defaults shown above.

### 3.2 Kinds

| Kind | Motion | Needs center | Completes |
|---|---|---|---|
| `hold` | Closes the loop at the current position with `kp`/`kd`. No motion. | no | immediately |
| `step` | Target jumps by `amplitude` from the current position (clamped to the limits). | no* | timed: within `tolerance` |
| `ramp` | Trapezoidal profile from the current position to `target` (relative to center) at `speed`, `accel`. The velocity setpoint is sent along with the position. | yes | timed: within `tolerance` of `target` |
| `sine` | Target = start + `amplitude`·sin(2πt/`period_s`), clamped to the limits. | no* | runs for `timeout_s` |
| `sweep` | Target ramps at `speed` between the ± limits, reversing at each; a continuous back-and-forth. | yes | runs for `timeout_s` |
| `find_center` | Ramps slowly toward each stop until the master's stall detector fires (≥1 A, no motion for 0.25 s); records both stops and center in `nodes.json`; returns to center. | no (creates it) | when both stops are found; fails if none within 120 s |
| `dwell` | Nothing, for `duration_s`. | no | after `duration_s` |

\* `step` and `sine` use the center if known, otherwise the current position, as the origin for
their limit clamps.

### 3.3 Completion

* `timed` — the move **passes** when the measured position is within `tolerance` of the goal before
  `timeout_s` elapses, and **fails** otherwise, with the final position and error in the detail.
  Applies to `step` and `ramp`. A Kp 150 spring working against about 3 N·m of friction settles
  roughly 1° short, so tolerances below 1.5° fail on friction, not on the move.
* `continuous` — the move has no goal; it runs for `timeout_s` and then holds, and passes unless
  aborted or faulted. `sine` and `sweep` always behave this way; the completion field is kept for
  symmetry.

A move also fails immediately if the drive is not enabled, if a stopping fault appears
(`fault_flags` non-empty), or if the test is aborted.

### 3.4 Feed-forward

Every cycle of a move the engine sends `tau_ff = ff_torque_nm + gravity_nm · sin(angle_from_center
− gravity_zero_deg)` as the effort command, so the spring supplies only the dynamic torque. The
AxonDrive effort clamp (Limits page, `max_effort_nm`, default 5 N·m) bounds it. To measure
`gravity_nm` on the bench: hold at several angles, read `effort_des` on the Move page's SEEN line,
and fit a sine.

### 3.5 Checks

The Move page's **Check** (and the calculator) evaluates a move against the AxonDrive limits
before it is saved or tested. The same checks are not run by the engine at test time; a hand-written
move that would fail them still runs, with the master clamping what it can. Write to the limits:

| Check | Fails when |
|---|---|
| C-1 | peak motor current (J·α + friction + feed-forward, through Kt·N·η) > current clamp |
| C-2 | spring torque (peak minus feed-forward) > spring clamp |
| C-3 | peak velocity > velocity clamp |
| C-4 | back-EMF headroom < 2 V on the bus |
| C-5 | bus current > supply limit |
| C-6 | profile time > `timeout_s` (timed ramp/step) |
| C-7 | feed-forward torque > effort clamp |
| C-8 | `target` or `amplitude` outside the ± limits |
| C-9 / C-10 | `kp` / `kd` above the Kp / Kd limit |
| C-11 | `speed` above the velocity clamp |
| C-12 | larger of the ± limits does not fit the position window |
| C-14 | Limits within travel | +/- limits inside half the specified range of motion (RB430: 100 deg) or working stroke (PB320: 34.5 mm) |
| C-15 | Speed within no-load | peak output speed below the specified no-load speed (8.5 rad/s; 0.23 m/s) |
| C-16 | Current within peak | estimated peak current below the specified peak current (34.6 A; 30 A) |
| C-13 | constant feed-forward above the effort clamp |

## 4. Test file

```json
{
  "test_id": "tR_B001",
  "name": "Bench smoke",
  "description": "First run on a fresh mounting: connect, enable, find center, ramps, sweep.",
  "type": "sequential",
  "dut": {"name": "Axon rotary actuator", "part_number": "RB430-02", "require_serial": true},
  "steps": [
    {"op": "connect", "node": 1},
    {"op": "select",  "node": 1},
    {"op": "limits",  "node": 1, "params": {"position_window_rad": 6.5}},
    {"op": "enable",  "node": 1},
    {"op": "move",    "node": 1, "move_id": "mR_B001"},
    {"op": "dwell",   "node": 1, "duration_s": 2.0},
    {"op": "move",    "node": 1, "move_id": "mR_B004"},
    {"op": "move",    "node": 1, "move_id": "mR_B005"},
    {"op": "move",    "node": 1, "move_id": "mR_B006"},
    {"op": "hold",    "node": 1},
    {"op": "disable", "node": 1}
  ]
}
```

### 4.1 Fields

| Field | Meaning |
|---|---|
| `test_id` | Unique id; equals the file name stem |
| `name` | Short name shown in the list |
| `description` | Longer text: purpose, preconditions, what a pass means |
| `type` | `sequential`, `parallel` or `timed` (see 4.3) |
| `dut` | What is under test (see 4.2a); optional |
| `steps` | Ordered list of step objects |
| `criteria` | Pass / fail criteria judged on the IMU analysis when the test ends (see 4.5); optional |
| `monitor` | The Monitor selection the test applies when it runs (see 4.6); optional. A `monitor` step switches it during the run |

### 4.2a DUT block

```json
"dut": {"name": "Axon rotary actuator", "part_number": "RB430-02", "require_serial": true}
```

| Field | Meaning |
|---|---|
| `name` | The device, subsystem or component under test, as it should read on the report |
| `part_number` | Its part number; shown on the serial-number dialog so the operator can confirm the right part |
| `require_serial` | `true`: pressing **Run** opens a modal dialog showing the DUT name and part number and asking for the serial number, typed or scanned (a barcode scanner types it and sends Enter, which also runs). **Cancel** abandons the run. `false`: the test runs without asking. |

The serial number is written into every report (CSV header rows `dut_name`, `dut_part_number`,
`dut_serial`; the JSON `dut` object; the text rendering) and is the second part of every file name of the run
(`test_results/<start stamp>_<serial>_<run no>/<start stamp>_<serial>_<what>_<run no>.<ext>`, 0.8.97), so the files of one unit can be found by name. Tests for a bench rig or a fixture
rather than a tracked unit leave `require_serial` false.

### 4.2 Step object

| Field | Type | Meaning |
|---|---|---|
| `op` | enum | one of the primitives below |
| `node` | int | ECAT node number (default 1) |
| `move_id` | string | `move` only: id of a move in `moves/` |
| `duration_s` | number | `dwell` only |
| `start_s` | number | `timed` tests only: when the step starts, seconds from test start |
| `params` | object | op-specific extras (see table) |

| op | What it does | `params` |
|---|---|---|
| `connect` | Opens the EtherCAT interface and scans the bus. Passes if at least one Axon is found. | — |
| `select` | Reads the node's object dictionary, PDO layout and scales; takes it to OP; starts the 400 Hz exchange. | — |
| `limits` | Sets AxonDrive's limits (the Limits page values). Keys are the `Limits` fields: `max_velocity_radps`, `max_effort_nm`, `max_kp`, `max_kd`, `position_window_rad`, `max_motor_current_a`, `max_spring_nm`. Omitted keys keep their current value. | any of the above |
| `enable` | CiA 402 enable: shutdown, switch on, enable operation, in floating impedance. Waits for the encoder alignment to finish (first enable after power-up). Fails if the E-stop input is asserted or the drive does not report enabled within 4 s. | — |
| `find_center` | Same as the `find_center` move kind without needing a move file: fast travel, slow approach near a known stop, return to center, dwell 2 s. A stop is recognised by stall: the command leading the joint by most of the spring-clamp reach with no motion for 0.25 s (or the stall current). **If both stops are not found within `timeout_s` (default 60 s rotary, 30 s linear) the drive is disabled** and the step fails. | `fast` (deg/s, default 50), `slow` (deg/s, default 12; `speed` is accepted as `slow`), `slow_zone` (deg, default 6), `accel`, `kp`, `kd`, `timeout_s` |
| `home` | Ramps to the node's center (0 deg) with acceleration and deceleration, settles within `tolerance`, holds there. The usual last motion step so every test ends at center. **If it does not arrive within `timeout_s` the drive is disabled** and the step fails. | `speed` (deg/s, default 45), `accel`, `tolerance` (deg, default 1.0), `timeout_s` (default 20), `kp`, `kd` |
| `move` | Runs the move `move_id`. | — |
| `dwell` | Waits `duration_s`. The deadman keeps being fed; the joint stays wherever the last step left it. | — |
| `hold` | Locks the joint at its current position. | `kp`, `kd` (default: last used, or 150 / 1.25) |
| `halt` | Stops any running generator and holds. | — |
| `disable` | Disables the drive (mode OFF, CiA 402 disable) and moves on. | — |
| `imu_zero` | (`imu: livox` zeroes the Livox Mid-360's IMU a `lidar_connect` step connected - `livox_sim` / `livox_real` when both are open; 0.8.103.) Reset the IMU to the origin: waits until it is still (`hold_s`), stores the zero attitude where it is (a VN-100 on USB tares itself, a board's IMU through its reference frame - the same store as the Sensors page's Set zero) and starts the Monitor's velocity / position track and g-force statistics over. Needs the GUI. In a parallel or timed test it is a setup step like `system`: it runs before any node's list starts, in file order, so the IMU is zeroed while nothing moves. First, before `system`, it zeroes a VN-100 on USB; after `system` it can zero a board's IMU. | `imu`: `any` (the board IMU of the step's node, else the first board IMU, else the VN-100 on USB, else the simulated one), `node`, `usb` or `sim`; `hold_s` (default 1.5) |
| `imu_connect` | Connects the VectorNav VN-100 on USB for the test (0.8.113), so a run does not depend on someone having connected it on the Sensors page. With no `port` every USB serial port is tried at every rate, as the page's Auto does; a VN-100 that is already connected is kept. `serial` is the serial number the sensor must have: the step fails on another one (leading zeros do not matter). `monitor` opens the Monitor window on this IMU: `true` for the Attitude group, or a Monitor selection without its source (`group`, `signals`, `window_s`, `track_mode`). The IMU is recorded and logged for the run from here on. The step fails when no VN-100 answers or it sends no data. Under `--sim` the simulated VN-100 stands in. Needs the GUI. A setup step: in a parallel or timed test it runs first, in file order - put it first, then `imu_zero` with `imu: usb`, then `system`. | `imu` (`usb`), `serial`, `port`, `baud`, `rate_hz`, `monitor` |
| `lidar_connect` | Connects the Livox Mid-360 and its IMU (0.8.103), so the IMU can be zeroed (`imu_zero` with `imu: livox`), shown on the Monitor and recorded for the test's IMU log and criteria. `lidar`: `sim` - the simulated lidar, which rides the robot's chain at the Livox mount; `real` - the lidar on the network (address from `lidar_ip`, else the system configuration's `lidars.livox`, else the settings file); `auto` - the simulated one under `--sim`, the real one otherwise. `mount` is the IMU's mount the test runs with, put into the robot model (`robot_model.imus.livox`): `mount_mm` [x, y, z] in the robot frame and `mount_rpy_deg` [roll, pitch, yaw] from level. A lidar that is already connected is kept. The step fails when the lidar does not answer or sends no IMU data. Needs the GUI. A setup step like `system` and `imu_zero`: in a parallel or timed test it runs first, in file order - put it after `system` and before the Livox `imu_zero`. When the test's Monitor selection names this lidar's IMU (`imu:serial:<the lidar's serial number>`; the simulated lidar is `47MCPSIM000001`) the selection is applied again once the lidar is connected, and the run's IMU log, criteria and track files are that IMU's. | `lidar` (`sim` / `real` / `auto`), `lidar_ip`, `host_ip`, `mount` |
| `monitor` | Switches every Monitor to the step's selection (`params.selection`, as Save to Test writes it): the linear motor's signals for its steps, the rotary's for its, All motors at the end (0.8.81); opens the Monitor window when none is up (0.8.97; `open: false` leaves it closed - the IMU named is recorded either way). The editor's palette records what the Monitor shows when the step is added | `selection`, `open` |
| `imu_track_clear` | Clears the Monitor's IMU tracks (the kept ones too) and starts its velocity / position and g-force statistics over; the IMU's own zero is not touched. A lane step: it runs where it is put - after the home, before the moves under test (in a parallel test put it after the sync that follows both homes). Passes with nothing to do when no IMU is being recorded. | — |
| `imu_track_save` | Saves the Monitor's IMU track since the last `imu_zero` / `imu_track_clear` to the run's folder as `<start stamp>_<serial>_<label>_track_<run no>.<ext>` in the Settings page's track format (0.8.97): `find_home_all` after the sync that follows both homes, `sine_move` after the moves. The Monitor need not be open - the recording is; fails when no IMU is being recorded. The editor's label entry names it. | `label` |
| `deenergize` | Disables the drive and **waits for the firmware to confirm MOTOR_DISABLED**; passes only on confirmation. Use it as the last step when the test must be known to have left the motor off. | `timeout_s` (default 3) |

Steps run against whichever master is current: a test that starts with `connect` and `select` is
self-contained; one that omits them assumes the GUI has already connected (the **Connect** button at the top right of the frame, which also
selects the motors; **Disconnect** stops a running test). For User mode write self-contained tests.

### 4.5 Pass / fail criteria on the analysis

A test can carry `criteria`: a list of `{"metric": name, "min": number or null, "max": number or null}`. When the test ends (not when it
is aborted), AxonDrive analyzes the IMU the Monitor is recording (its tab picked on the Monitor, or named in the test's `monitor` selection) over the
window from the last `imu_track_clear` / `imu_zero` step that passed to the end, and the step response of the IMU's attitude over every
`move` / `coupled_move` whose move is a `step`. Each criterion becomes a result row after the steps - `criterion: <label>`, pass or
fail, with the value and the bound in its detail - and a failing criterion fails the test. A criterion whose metric could not be
measured (no IMU recorded, no step move) fails as *not measured*. The editor's **Pass / fail criteria** panel adds and removes them
(the metric from a list, min and / or max); the report's text shows the g-force table and the step table under the steps, and the
`.json` carries `criteria` and `metrics`.

**Criteria are judged only on a run that completed (0.8.119).** When a step failed, the criteria are not evaluated: each gets a result
row with status `skipped` and the detail `not judged: the run stopped at step N (<step>)`, and the `.json` carries an empty `criteria`
list. The failed step is then the one cause on the result panel. (Before, a run that never connected its IMU failed every one of
that IMU's limits as *not measured*, and a run that ended in a drive fault could pass a g-force minimum on the jolt of the fault.)
The setup steps also recover on their own from a connection that went silent since it was made: `imu_connect` closes a VN-100 that
sends no data and looks for the sensor again, `lidar_connect` connects the lidar again.

**A criterion on one IMU of the run (0.8.117).** A run can record more than one IMU (the VN-100 and the lidar's). A criterion with
`"imu"` is judged on that IMU, over the same window: `"usb"` the VN-100 (the simulated one stands in under `--sim`), `"livox"` the
lidar's IMU, `"sim"` the simulated VN-100, or part of a serial number. Without `"imu"` it is judged on the test's own IMU (the one the
`monitor` selection names), as before. So one test can hold each IMU to its own limits:

```json
"criteria": [
  {"metric": "imu.gl.vec.max", "imu": "usb",   "min": 0.2,  "max": null},
  {"metric": "imu.gl.vec.max", "imu": "livox", "min": 0.17, "max": null}
]
```

The result row reads `criterion: usb - <label>` with the IMU's name and serial number in its detail
(`imu.gl.vec.max [VN-100 0100133994] = 0.33 g (min 0.2)`); a criterion naming an IMU the run did not record fails as *not measured*.
The report's text carries a g-force table for each IMU, and the `.json` carries them under `metrics.imus`. In the editor, the
**IMU** box beside min and max picks it (*test's*, usb, livox, sim, or type part of a serial number). The FAIL screen shows the bound
in its **Pass Criteria** column.

The metrics (`src/imu_analysis.py`, `catalog()`):

| Metric | Meaning | Unit |
|---|---|---|
| `imu.g.{x,y,z,vec}.{max,min,mean,range}` | the g force as the accelerometer reads it (gravity included) | g |
| `imu.gl.{x,y,z,vec}.{max,min,mean}` | the linear g force (gravity removed: the shaker's figure) | g |
| `imu.att.{pitch,roll,yaw}.{max,min,mean,range}` | the attitude as the IMU reports it (zero corrected) | deg |
| `imu.rate.{x,y,z,vec}.{max,min,mean}` | the angular velocity | deg/s |
| `step.rise_s.{max,min,mean}` | rise time, 10 to 90 % of the change | s |
| `step.peak_s.{...}` | time to the peak | s |
| `step.overshoot_pct.{...}` | overshoot, % of the change (0 when none) | % |
| `step.settle_s.{...}` | settling time: the last time the attitude leaves a +-2 % band around its final value | s |
| `step.sse_deg.{...}` | the peak-to-peak of the last 0.3 s (how quiet it is at the end) | deg |
| `step.peak_deg.{...}`, `step.final_deg.{...}` | the peak and the final value of the attitude | deg |
| `step.count`, `imu.samples` | how many step responses / IMU samples were measured (a test can require them) | - |

The `step.*` figures are taken over every step move of the test - max is the worst repeat, min the best, mean the average - so a test with
three or six repeated steps is judged on all of them. The attitude channel is the one that swings most during the move (pitch for the
RCM fixture's rotary). A step move for this analysis should hold its target for the whole response: `completion: continuous` with
`timeout_s` of a few seconds (`mS_R001` / `mS_R002` and `mS_L001` / `mS_L002`: +-5 deg and +-5 mm, held 3 s). The step tests `tS_R001`
(rotary) and `tS_L001` (coupled linears) run three +5 / -5 pairs after `imu_zero`, home and `imu_track_clear`, with criteria on the
overshoot (25 %), the settling time (1.5 s) and the rise time (1 s) - placeholders to tune from real runs. `t_R001_R1_L2_L3` connects both IMUs itself, before its `system` step connects the motors (0.8.118: `lidar_connect` first, then
`imu_connect` for the VN-100, which opens the Monitor with a tab for each IMU, then an `imu_zero` for each) and holds each to its own limits on the linear g force over its sines (0.8.117): the VN-100
0.2 g or more on the vector and X, 0.08 g on Y and Z; the lidar's IMU, lower on the torso, 0.17 g on the vector (the VN-100's limit scaled by the IMUs' distances from the hip). It names
`arm_rcm_R1_L2_L3.json` - the rig's wiring, the rotary on node 1 - so the system step refuses it where the motors come up in another
order, the simulator's among them (linear, linear, rotary); `t_R001_L1_L2_R3` (0.8.96) is the same fifteen steps with the coupled
linears on nodes 1 and 2 and the rotary on node 3, naming `arm_rcm.json`: the one to run under `--sim`.

### 4.6 The Monitor selection of a test

A test can carry `monitor`: the Monitor's selection, written by the Monitor's **Save to Test** button (enabled while a test is chosen in
the Test page's list) or taken by the editor's **Monitor while the test runs** panel (**Take the Monitor's selection**; **None** drops it).
Every test shipped carries one: the simulated rotary's board IMU (`imu:serial:100425`), the Attitude group and the three zero-corrected
attitude channels, so a run under `--sim` shows the IMU riding the motor; on a rig without that IMU the selection waits for it. When the test is run, every Monitor open shows that source and those signals
in place of the system configuration's selection, and the IMU it names is recorded even with no Monitor open - the run's IMU log
and criteria then have their recording. The object is what the Monitor's **Save Config** writes into the system configuration:

```json
"monitor": {"source": "imu:serial:100426", "group": "G force", "signals": ["g_x", "g_y", "g_z", "g_vec"], "window_s": 10.0,
            "selections": {"imu:serial:100426": {"shown": ["g_x", "g_y", "g_z", "g_vec"], "hidden": ["att_pitch"]},
                           "motor:MR_003": {"shown": ["position_rad", "actuator__velocity__fxp_radps"], "hidden": []}},
            "selection_list": false, "track_mode": "shaker", "lever_mm": [300, 0, 0], "keep_tracks": false, "track_3d": true, "track_rezero": false}
```

A `monitor` **step** carries the same object in `params.selection` and applies it when it runs (`tD_TORSO_001` uses three: the linear motor for the bow steps, the rotary for the hip steps, All motors at the end). `source` is the tab in front: `motor:<motor id>` (the id in the system configuration, `MR_003`, `ML_001` ...), `all` (every motor
overlaid) or `imu:<key>` (`serial:<serial number>` for a VN-100 and the simulated IMUs, `host:<node>` for a board IMU without one);
`group` is the group button (`""` for All); `selections` is every source's selection - `shown` is plotted, `hidden` is kept in the
Monitor's selection list but off the chart - with the history keys as names (a motor's PDO field names, an IMU's channel names:
`att_pitch`, `rate_x`, `g_vec`, `pos_x` ...); `signals` repeats the shown list of `source` (a file with `signals` and no `selections`,
from 0.8.79, still applies). The last five are an IMU's: the track mode, the arm mode's lever in the robot frame (mm; the IMU's mount by
default), Keep previous tracks, the 3-D track box and Re-zero at home (0.8.84: off, the track is drawn where the IMU is, the origin at
the hip axis). A source that is not connected when the test starts is shown when it appears.

### 4.3 Test types

* **sequential** — steps run in order; each must complete before the next starts. The first `fail`
  stops the test and the remaining steps are marked `skipped`.
* **parallel** — the steps are grouped by `node`; each node's steps run in order as their own
  sequential list, and the lists run at the same time. The test ends when every list has completed.
  A failure stops that node's list only. In the editor a parallel test shows one tab per actuator.
* **timed** — every step has `start_s`; the engine launches each at its offset and the test ends when
  all have completed. Steps may overlap. `start_s` is relative to the start of the test, not of the
  previous step.

With one actuator on the bus, `sequential` is the type to use. `node` is carried on every step so
tests do not need rewriting when a second node is added.

### 4.4 Abort and safety

**Stop** on the Test page, or **E-STOP** anywhere, sets the abort flag: the running step returns
`aborted`, pending steps are marked `aborted`/`skipped`, and the engine quick-stops the drive. The
master's own protections — deadman, working-counter watchdog, spring-torque clamp, position window,
velocity and current clamps — remain in force throughout a test. Nothing in a test file can raise
them; the `limits` primitive can only set what the Limits page allows.

### Control modes

The mode numbering differs between firmware generations, so AxonDrive picks the table from the reported
`firmware_version` and shows mode names from it. **The same number means different things on each**: on 1.x,
10 is an open-loop stepper spin that runs a joint into its stop (seen on Nov 2 2026); on 3.x, 10 is unused.

| # | 3.x releases and dev 3.0 builds | 1.x releases (1.7.3-2 and kin) |
|---|---|---|
| 0 | OFF | OFF |
| 1 | MOTOR_CURRENT: open-loop q-axis current | same |
| 2 | MOTOR_POSITION: motor-side position loop | same |
| 3 | MOTOR_VELOCITY: motor-side velocity loop (Spin) | same |
| 4 | ACTUATOR_EFFORT: output effort, friction-compensated | same |
| 5 | ACTUATOR_IMPEDANCE: actuator-frame spring-damper on `cmd__actuator__*` | linear builds: as 3.x; **rotary builds: the joint impedance controller on `cmd__joint__*` with `gain__joint_impedance_*`** |
| 6 | ACTUATOR_VELOCITY (refused: the 6.2 driver maps it to OFF) | JOINT_TORQUE |
| 7 | STEPPER_POSITION (bring-up) | JOINT_IMPEDANCE: joint-frame spring-damper |
| 8 | STEPPER_VELOCITY (bring-up; runs until stopped) | JOINT_POSITION |
| 9 | SYS_ID | STEPPER_POSITION (bring-up) |
| 10 | - | STEPPER_VELOCITY (bring-up; runs until stopped) |
| 11 | CASCADE_POSITION | SYS_ID |

AxonDrive drives every move, jog and hold in mode 5 and Spin in mode 3. On a rotary 1.x build it routes its
position, velocity and effort commands to `cmd__joint__*` and reads position from `js__joint__position`, because
that is what mode 5 closes on there (the log says so at Select). Writing `mode` from the Monitor page's Write box
sets an override used wherever the GUI would send 5; stepper, SYS_ID, ACTUATOR_VELOCITY and OFF are refused as
overrides. Each motor keeps **starting gains per mode** in the system configuration (`mode_gains`), loaded into the
manual Kp/Kd fields when the mode or the tab changes and recorded by "Save gains for this mode" on the Move page;
type defaults apply until a pair is saved (rotary 150/1.25 for 5, 20/1 for 7 and 8; linear 20000/300, 2000/100).

A `move` or `coupled_move` step with `"must_reach": false` in its params is a **park**: the ramp runs, and ending
short of (or past) its target does not fail the step, which reports "parked (not judged on position): ...". Use
it to leave an arm against a hard stop (the RCM test ends with the linears parked at the top this way); the joint
keeps holding where the ramp ended.

### Why a test fails versus aborts

**ABORTED** means an operator stopped it: the Test page's Stop, E-STOP, or the window closing. Everything else is a
**FAIL** of the step that saw it, with the reason in the step's detail: a firmware fault (`faults [PHASE_IMBALANCE]`,
`[OVER_CURRENT]` ...), a link loss, the coupled-group guard (skew, a member dropping out), a bus voltage below the
`min_bus_voltage_v` limit (supply droop or a supply in current limit; set it on the Limits page, 0 = not checked), or a
motor not following its sine: a sine move's `max_tracking` (units; 0 = off) is the lag behind the command, held for
0.25 s after the first half period, that fails the move. Every sine step reports its worst tracking error, so set
`max_tracking` from measured runs (a PB320 at Kp 20000 lags a 10 mm, 4 s sine by 2-3 mm when healthy). The lag is
measured against the command the drive has had, not the one about to be sent (0.8.100): when the host itself stands
still (the GUI process busy; 0.3 s seen in `--sim`), the command jumps, the motor does not, and the step's detail says
*the host stood still n time(s), x s at the longest* - host latency, logged as such, not motor error.

### Per-motor Move page defaults

Each motor's entry in the system configuration also carries `manual`: the Move page's manual-control defaults in
display units - `jog` (mm/s or deg/s), `amplitude`, `period_s`, `ramp_speed`, `sweep_speed`, `margin`. They load into the
fields when the tab or the configuration changes and follow the fields as you edit them (Save System Config keeps
them), so a gentle jog for the arm with the fixture (2 mm/s) and a quicker one for a bare motor (10 deg/s) live
side by side. `search_force` in the `home` set is the push Find Home uses above the gravity ff (300 N / 6 N m by
default; 500 N and 15 N m for the arm with the RCM fixture).

### Gravity-loaded axes

An `enable` leaves the joint floating (Kp = Kd = 0) by default. On a vertical axis that is a release, so:

- `enable` takes `hold: true` (plus optional `kp`, `kd`, `ff`) to hold the current position the moment the drive is
  operation-enabled; the Enable page has "Hold position on enable" per motor (saved in the configuration as
  `hold_on_enable`), using the motor's mode-5 starting gains and its gravity ff.
- The Find Home speeds row has **gravity ff** (N for a linear, N m for a rotary): a constant effort applied through
  Find Home, Go Home and the hold after an enable, so a loaded axis lifts itself and the stall detector sees the stop,
  not the weight. Steps take it as `ff` in `find_center` and `home` params. Measure it once: hold at Kp with ff 0,
  read the steady error on the "command on the wire" line, ff = Kp x error, sign toward + travel.
- Find Home now fails if the axis does not return to its center within `center_tolerance` (2 mm / 2 deg): "cannot lift
  the load (gravity vs the spring clamp or current limit) or obstructed". Raise Max spring force and Max motor current
  on the Limits page to what the load needs; the spring clamp caps the force at Kp x reach.
- A sine whose worst tracking error reaches 90 % of its amplitude fails as "did not follow the sine at all" whatever
  `max_tracking` says (seen Nov 3 2026: an arm sat on its lower stop for 30 s and the test passed).

### Soft release (graceful disable)

Disable, Disable all, the application closing, the coupled-group guard (a member dropping out, a skew trip) and
the `deenergize` step (`soft: false` turns it off) no longer cut the drive while the joint carries a load. Each
motor is brought to rest first, members of a group in parallel: 1. hold where it is with its saved gains and gravity
ff; 2. when it has a gravity ff, walk the target in the direction gravity pulls at 5 mm/s (5 deg/s) with the gains
intact until the joint stops following (resting on its stop or a support) or the stroke is used up; 3. ramp Kp and ff
to zero over 2 s with the target pinned to the joint and Kd kept for damping, pausing while the joint moves faster
than 30 mm/s (30 deg/s); 4. ramp Kd to zero over 1 s; then mode OFF and disable. The log carries one line per motor
("lowered 31.2 mm to rest, gains ramped to zero, disabled at …"). E-STOP is unchanged: immediate quick stop and OFF.

### Multi-axis tests (t_A001 and friends)

A test whose steps touch more than one node (or use `coupled_move`) gets a `tm` id when it is saved from the
editor; single-axis tests keep `t` (rotary) and `tL` (linear). For "every motor does its own thing at the
same time" use the *parallel* type: one step list per node, and a `sync` step with the same label in each
list is a barrier they all leave together. Give a `move` or `coupled_move` step a duration and it overrides
the move's own timeout for that step (how long a continuous sine or sweep runs). On a coupled group the
`enable`, `disable`, `deenergize`, `find_center` and `home` steps act on the whole group when any member is
the step's node, and `coupled_move` runs the move on the group with the skew guard. A `system` step (params `config`: a file under systems/; optional `interfaces`: NIC names to tick) connects every
ticked interface, loads the configuration and selects every motor, so a test can run from a cold window in user
mode (the step does this itself: the Connect button's jump to the Robots page is not used during a test). When no `config` is given and none is loaded,
the step identifies the robot from the motors found, as the Robots page does: exactly one saved configuration whose motors fit is loaded, and with several or
none the discovery defaults stay; in a parallel or timed test it runs before the node lists start. `tests/t_A001.json` is the
RCM tester: it opens with a `system` step for arm.json, then group A and the rotary each enable and find their stops, meet at barrier `go`, run their sine
(`mL_A001`, `mR_A001`) for 30 s, and de-energize; PASS means every step passed.

In a *timed* test every step - actions included - starts at its own `start_s` in its own thread, so two
steps on one node with the same start time run at the same time. Stagger them.

## 5. Node calibration file

Written by `find_center`; read before any ramp or sweep.

```json
{
  "1": {
    "node": 1,
    "serial": "Apptronik",
    "motor_type": "rotary",
    "gear_ratio": 80.0,
    "center_rad": -1.289,
    "stop_pos_rad": 0.459,
    "stop_neg_rad": -3.037
  }
}
```

Values are **radians**, absolute in the actuator's frame. They change if the actuator is remounted
or the output is re-indexed; delete the entry or run `find_center` again.

## 6. Result file

One per run in `axddata/`, named `<YYYYMMDD_HHMMSS>-<test_id>-<name>[-SN<serial>]`: a `.csv` report (auto-saved; header block then one row per step), the `.json` below, and a `.txt` rendering
of the same content beside it (the text shown in the Results dialog).

```json
{
  "test_id": "tR_B001",
  "name": "Bench smoke",
  "description": "...",
  "type": "sequential",
  "outcome": "FAIL",
  "dut": {"name": "Axon rotary actuator", "part_number": "RB430-02", "serial": "A2-0117"},
  "started": "2026-10-23 10:09:10",
  "duration_s": 97.5,
  "steps": [
    {"index": 0, "label": "connect (node 1)", "status": "pass", "detail": "1 slave(s), 1 Axon", "t_start_s": 0.0, "t_end_s": 0.4},
    {"index": 6, "label": "move mR_B004 (node 1)", "status": "fail", "detail": "did not reach -0.765 rad in 30.0 s (at -0.779, error 0.014)", "t_start_s": 55.1, "t_end_s": 85.1}
  ]
}
```

When an IMU is being recorded during the run (its tab picked on the Monitor, or named in the test's `monitor` selection), the run's IMU samples are written as `imu_data/<same stem>.ulg` (ULog: QGroundControl, Flight Review, PlotJuggler, pyulog; topics vehicle_attitude, vehicle_angular_velocity, sensor_combined, vehicle_local_position and axondrive_imu with every recorder channel; the steps as logged lines) and `.csv` beside it. `outcome` is `PASS` when every step passed, `ABORTED` if the run was stopped, otherwise `FAIL`. A test with `criteria` has one result row per criterion after the steps (`criterion: ...`) and `criteria` / `metrics` objects beside `steps`; a failing criterion makes the outcome `FAIL`.
**More than one IMU in a run (0.8.104).** Every IMU a run uses is recorded and logged: the IMU the test's `monitor` selection names (the test's IMU: the criteria and the step responses are its), any IMU an `imu_zero` step zeroes, and the lidar's IMU a `lidar_connect` step connects. The test's IMU is written as `<run>_imu_monitor_<NNN>.ulg` / `.csv` as before; each other IMU as `<run>_imu_<kind>_<serial>_monitor_<NNN>` (`imu_vn100_100426_monitor`, `imu_livox_47MCP370030100_monitor`). An `imu_track_save` step writes a track for each: `<label>_track` for the test's IMU and `<label>_<kind>_<serial>_track` for the others (an IMU no Monitor shows is tracked in the test IMU's track mode, on its own mount). The report says which is which:

```json
"imus": [
  {"key": "serial:47MCP370030100", "short": "Livox Mid-360 IMU 47MCP370030100", "label": "Livox Mid-360 IMU - Ethernet, lidar at 192.168.1.3 (serial 47MCP370030100)",
   "slug": "livox_47MCP370030100", "primary": true, "monitor": "imu", "track_mode": "arm", "mount_mm": [0, 1000, -100], "mount_rpy_deg": [45, 0, 270], "samples": 6245},
  {"key": "serial:100426", "short": "VectorNav VN-100 100426", "slug": "vn100_100426", "primary": false, "monitor": "imu_vn100_100426", "track_mode": "arm",
   "mount_mm": [0, 1200, -150], "mount_rpy_deg": [270, 0, 90], "samples": 6240}
]
```

Each IMU log also carries three channels made for comparing IMUs, `link_pitch`, `link_roll`, `link_yaw` (degrees): the attitude of the link the IMU rides on, in the robot frame, worked out from the IMU's own attitude, its mount in the robot model and the joints' positions when its track was last reset. Two IMUs on the same link report the same three angles whatever their mounts and zeros; they are empty when no motor's center is known. The Analyze window's Repeatability tab names every IMU, compares each with itself over the runs, and compares the IMUs of a run with each other.

Step `status` is one of `pass`, `fail`, `skipped`, `aborted`. Details for moves report positions in
radians (the master's unit); the degree equivalent is radians × 57.3.

## 7. Writing a test: checklist

1. Give every move a name that says what it does and a `description` on the test that says what a
   pass means.
2. Start with `connect`, `select`, `limits`, `enable` unless the test is only ever run from a
   connected GUI.
3. Run `find_center` (mR_B001 or the primitive) once per mounting before any `ramp` or `sweep`.
4. Keep `tolerance` at or above 1.5° unless Kp is raised; keep `timeout_s` above the calculator's
   total time with margin.
5. Put a `dwell` of a second or two between moves so the joint settles and the telemetry shows it.
6. End with `home` so every test leaves the joint at center, then `hold` (joint stays put under power), `disable` (joint goes limp) or `deenergize` (limp, and confirmed) — choose deliberately.
7. Validate before committing: in the GUI, Check each move and open the test in the builder (Save
   runs the validator); or from Python:

```python
from axondrive.motion import Move
from axondrive.testplan import Test
moves = Move.load_all()
t = Test.load("tests/tR_B003.json")
print(t.validate(moves) or "ok")
for m in moves.values():
    print(m.move_id, m.validate() or "ok")
```

## 8. Import and export

**Export …** on the Test page writes the selected test and every move it references into a folder
of your choice. **Import …** reads a test file; if its id is already in use the test is saved under
the next free id, and any referenced move file found beside the imported file is copied into
`moves/` (existing moves are not overwritten). Missing moves are reported.


## Session Recording and Analysis

From 0.8.24 every motor is recorded for the whole of a test at 400 Hz, into `reports/<test stem>_monitor_<motor>.csv` beside the report (one column per telemetry and command field, relative time; from 0.8.86 the last two columns, `t_mono_s` and `t_epoch_s`, are the host's monotonic clock and Unix seconds, the same two the IMU log `imu_data/<stem>.csv` and the Monitor's Save track carry, so the recordings of one run line up to the sample), and analyzed when the test ends into `<test stem>_analysis.json`: per signal min, max, mean, RMS, standard deviation and peak to peak, and the tracking error (max, RMS, mean) of position, velocity and effort against their commands. The Status Log prints one line per motor. The same files, the analysis and a 50 Hz copy of the recordings are sent to AxonFleet with the result. `src/analysis.py` recomputes the analysis from a recording: `python -c "from src.analysis import analyze_file; print(analyze_file('reports/x_monitor_ML_001.csv', 'linear'))"`.


## Test Version

A test file may carry `"version": "1.2"` (any short string). It is written into the report (`.json` and AxonFleet) so a result is tied to the version of the test that produced it; bump it when the steps or the limits change. A test without one shows the AxonDrive version in AxonFleet instead.


## Threads and the Window

The test engine runs each step on its own thread; only the Tk thread (the one that runs the window) may touch tkinter. Code that runs on a worker thread and needs the window - to log a line, to connect, to show a result - hands the work to `app.ui_call(fn, *args)`, which the window runs within 50 ms; `app.log()` is already safe. Calling `after()` or any widget from a worker thread wedges the window (0.8.36), and `simulation/test_gui_stubs.py` fails the build if such a call is added.
