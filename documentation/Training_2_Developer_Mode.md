# AxonDrive Training, Part 2 - Developing Tests (Developer Mode)

*For engineers who connect the bench, configure motors, define moves and write tests. Assumes Part 1. AxonDrive 0.8.113, November 2026.*

## 1. The Configure sidebar

Choose **Configure** on the launch screen. The application opens as a window inside the launch frame: move it by its title bar, resize it by its edges, use the square icon to fit it to the frame, and the house icon to go back to the launch screen (the bus stays open). The Connected / Disconnected banner at the top right of the frame follows what you do on the Connect and Select pages.

Down the left is the sidebar, in the style of QGroundControl's Vehicle Configuration: **Overview, Connection, Robots, Select, Motors, Sensors (with Lidars and IMUs > VN-100, Livox Mid-360 IMU under it since 0.8.101), Battery, Collision, Failsafes, Failure Injection, Drive Modes, Joystick, Radio, Return & Dock**, a divider, then **Parameters, Firmware, Test** and **Monitor**. The box above it, *Search configuration...*, filters it. An item with a list under it folds (0.8.107): **Sensors**, **IMUs** inside it, and **Motors** show a small triangle and are closed until clicked; a click opens the item's page and its list, a second click closes it. Motors lists the configuration's motors - a click on one opens the Motors page with that motor active; the page is otherwise as described below. **Moves** folds too (0.8.108): the motors under it, and under each motor the saved moves for its type (rotary or linear); a click on a move opens the Moves page with that motor active and that move picked. **FRU-Joints** (0.8.110; *Joint* before) folds as well: under it the robot's FRUs - Torso, Head, Left Arm, Right Arm, Left Leg, Right Leg, Wheelbase, as the robot picked on the Robots page has them - and under each FRU its joints (an arm: Shoulder, Elbow, Wrist, Hand; a leg: Hip, Knee, Ankle, Foot; the torso: Waist yaw, Waist pitch (bow), Waist roll; the head: Neck pitch, Neck yaw; the wheelbase: Z stage, Wheel drives). A click on a FRU or a joint opens the FRU-Joints page with it marked; the page lists every joint with its axes and the motors the loaded configuration drives it with. Tests are listed where they belong (0.8.111): under a joint the tests that move it, under a motor of Motors the tests that run it and the bench tests for its type; a click on a test opens the Test page with it chosen and the test editor up. The Test page's own list is under the same headings (see Part 1). A test's row in the sidebar ends with its motors in brackets; when rows are wider than the sidebar it scrolls sideways (the scrollbar along its bottom, or Shift + wheel; 0.8.112), and the folding triangles sit at the left of the rows. The search looks inside closed items and finds a motor or a move by name. The pages this guide describes are these:

| Section of this guide | Where it is in the sidebar |
|---|---|
| 2. Connect | **Connection** |
| 3. Select | **Select** |
| 4. Limits | **Failsafes** (the page is titled "Failsafes - the software limits") |
| 5. Enable, 6. Move | **Motors**, tabs Enable and Move |
| 7. Test editor and the test steps | **Test** |
| the Monitor window (Training, Part 1) | **Monitor** |
| 12. Parameters | **Parameters** |
| 13. Robots | **Robots** |

Work through Connection, Select, Failsafes and Motors left to right the first time; after that any page can be used on its own. **F1** opens this help at the page you are on. [The Configure Window](50_configure.md) describes every item, what works today and what is planned.

## 2. Connect

Tick the Ethernet interfaces that have motors on them (or the simulator box for simulated motors) and press **Connect**. One EtherCAT master opens per ticked interface and scans its bus. The slave table lists every device per bus with its node type, motor type (from the firmware), hardware version and identity; each motor found gets an id (`ML_001`, `MR_003`: counted across buses in discovery order). This page only connects. The motor name boxes and the Save / Save as ... buttons are on the **Robots** page, which opens by itself when the scan ends.

**Motor port order (0.8.122).** The buses are opened, and the motors numbered, in the order of the ticked ports in the list. Left to itself that is the order Linux found the adapters, which follows the USB hub port each one is plugged into, so moving a plug moves the motors. To fix the order: tick the motor ports, put them in motor order with the up and down arrows beside each port, and press **Save port order**. From then on the saved ports are listed first, in the saved order, and ticked, and every other wired port (the laptop's own port, a docking station's port, the lidar's port) is listed after them, unticked. The line under the buttons shows the saved order. If a saved port is not present - its adapter is unplugged or was not renamed - it is shown in red as NOT FOUND and **Connect** stops with a message that names it, so the other motors do not quietly move up one bus; plug it in and press **Refresh list**, or press **Clear saved order**. With no saved order, ports whose names start with `ethercat` (named by a udev rule, such as `ethercat_R1`) are listed first and ticked and the others are unticked; with no such port every wired port is ticked, as before. The order is saved for this computer in `axondrive_settings.json` (`motor_ports`), not in a system configuration.

The **Connect** button at the top right of the frame does the same from anywhere (with the simulator ticked the three simulated buses are connected; live, the wired ports ticked here):

![The connection state and its button in each state](images/topbar_connection.png)

The **state** is plain coloured text with a dot - **Disconnected** (red), **Connecting ...** (amber), **Connected - N buses / N motors** (green), **Link lost** (amber) - and is not clickable. The **button** next to it is solid and raised and changes the state: **Connect** (green) when nothing is open or the link was lost, a grey **Connecting ...** while the buses are scanned, **Disconnect** (slate) when a bus is open. **Disconnect** brings every motor to rest (a soft release, then the drive is disabled), stops the cyclic exchange, closes every bus and clears the Connection, Select and Enable pages; it asks first if a drive is enabled or a test is running (a running test is stopped and saved as ABORTED), and a system configuration with unsaved changes is kept. With no interface ticked, **Connect** opens this page instead.

When a connect finishes the **Robots** page opens (developer mode): the robot is identified from the motors found, and when exactly one saved configuration fits it is loaded and the motors are selected without further steps (see section 13). Rescan on this page does not leave the page.

## 3. Select

Tick the motors to use (SELECT column), rename (double-click), and put mechanically coupled motors of one type in a group by clicking the **COUPLED** cell (`[ - ]` -> `[ A ]` -> `[ B ]` ...). Press **Select and Read Node Information**: each motor's object dictionary, PDO layout and fixed-point scales are read, its cyclic exchange starts, and it gets a tab showing its interface table. The green text beside the button reports progress and "done". Every motor receives its limits here, from the configuration or the specification defaults for its type.

You rarely need this page: the **Robots** page ticks every Axon found and presses this button for you right after a connect (or when it applies a configuration). Use it to choose motors by hand.

## 4. Limits

One tab per motor. The values are AxonDrive's ceilings, enforced in the master every cycle: velocity, feed-forward effort, Kp, Kd, position window from the enable point, motor current, spring force (Kp x error). The specification column shows the part's own numbers; Apply refuses values above them and refuses rotary-scale values on a linear motor (and vice versa). **Travel override** replaces the specification stroke for one unit whose real stroke differs. **Apply limits** sends them; **Save System Config** keeps them.

## 5. Enable

The table shows every motor's CiA 402 state, position and faults. Click a row to make it the active motor; **Enable / Disable / Fault reset** act on it (and on its whole coupled group); the **all** buttons act on every motor. The E-stop input line must be CLEAR before a drive will enable. A 1.7-interface drive (the PB320s) is enabled through its SDO mode service; the log shows the handshake. An already-enabled drive is left alone.

## 6. Move

The top bar shows the coupling state: grey (no groups), green (coupled), yellow (decoupled: click to toggle; decoupling makes every member an independent motor and switches off the skew guard, for freeing a mechanism, not for tests). Under it, when a group member is the active tab, the group's **skew limit** and each follower's **position delta** and **phase**.

**Move definition.** Name, Type (hold, step, ramp, sine, sweep, find_center, dwell), limits from the center, target, amplitude, phase, speed, accel, period, Kp, Kd, completion (timed = done when within tolerance; continuous = runs for its timeout, then holds), timeout, tolerance, feed-forward torque, gravity terms. **Check** runs the C-checks (C-1 .. C-16: travel, speed, torque, current, time, window) against the active motor and, for a group, every member; **Test** runs the move once (as a coupled move on a group); **Stop** aborts it and holds; **Save** writes `moves/<id>.json`. **Find Home / Go Home** act on the active motor or its group; **Find Home All / Go Home All** on every motor. Find Home runs each motor to both hard stops by stall detection, ignoring the move limits and the position window, and records the center.

**Manual controls** (targets, jog, generated sine/step/ramp, sweep between stops) are for exploring a unit, not for tests; the "command on the wire" box shows exactly what is sent and what the firmware reports.

## 7. Test editor

**New** or **Edit** on the Test page. Id, name, description, DUT name and part number, whether a serial is required, and the **type**:

- **sequential** - one list, one motor at a time, in order; a failure skips the rest.
- **parallel** - one list per node, the lists run at the same time in their own threads; a failure skips the rest of that list only. `sync` steps with the same label are barriers.
- **timed** - every step has a start time on one clock from test start and runs in its own thread when its time comes (actions too: give them start times, two steps on one node at the same time run at the same time). `sync` steps are timestamped checkpoints.

Drag steps from the palette into a node's list; moves come from the move library. Per step: node, start time (timed), duration (dwell, and for a move or coupled move an override of the move's timeout), sync label. **Save test** assigns the id (`t`, `tL`, `tm`) for a new test.

## 8. Parallel execution and synchronization in detail

In a parallel test the engine groups the steps by node and runs each node's list in its own thread, in list order. The lists are independent: node 3 does not wait for node 1 unless a step says so. The only step that says so is **sync**.

**sync (barrier).** When the test starts, the engine looks at every `sync` step and builds, per label, the set of nodes that have a sync with that label. When a list reaches its sync, it records its arrival time and waits until every node in the set has arrived, then continues; the step's detail reports how many met, the spread between first and last arrival, and who was first. If a node does not arrive within `timeout_s` (default 30 s; tm01 uses 120 s because Find Home takes up to 17 s) the sync fails on the waiting nodes. A label that appears on one node only is a barrier of one and passes immediately. Put the sync right before the steps that must begin together; everything before it (enable, find_center) can take as long as it takes.

**coupled_move.** Runs a move on the step node's coupled group: the group's leader runs the move, the followers mirror the leader's targets every 5 ms in their own frames, each with its delta and phase, and the skew guard disables the group if the unintended skew exceeds the limit or a member faults or loses its link. The engine feeds every bus's deadman while it runs. With a sine or sweep the followers' phase shifts the wave in time: a quarter period on a 4 s sine is `phase_s 1.0`.

**Durations.** A continuous move (sine, sweep) runs for its duration, then holds; a timed move (ramp, step) finishes when it settles within tolerance or fails at its timeout. A step's duration overrides the move's timeout, so one sine file serves tests of different lengths.

**timed tests** schedule on one clock: every step's `start_s` is from test start, the engine starts it then whatever else is running, and a `sync` there is a checkpoint that records how late it was. Use it when the timing between motors is the point; use parallel with barriers when "together after both are ready" is the point.

## 9. The test steps

| Step | Node | What it does | Params | Proven |
|---|---|---|---|---|
| system | any | connect every ticked interface, load a system configuration (when none is named and none loaded, the one saved configuration that fits the motors found), select every motor; runs before the lists in a parallel/timed test | config (file in systems/), interfaces (optional list) | bench (tm01, Oct 30: PASS in 56.5 s from a cold window) |
| connect | 1 | open the bus of node 1 (single-bus tests) | - | bench (t001-t004, tL01, tL02) |
| select | n | select the node and start its cyclic exchange | - | bench |
| limits | n | apply limit values to the node's master | any Limits field, SI | bench (tL01, tL02) |
| enable | n | CiA 402 / SDO-mode enable; the whole coupled group; a live drive is left alone | - | bench (all tests, tm01 group) |
| find_center | n | find both hard stops by stall, record them and the center, return to center; the whole coupled group at once | fast, slow, slow_zone, center, accel, timeout_s, kp, kd | bench (t001, tL02, tm01 group) |
| home | n | ramp to the center and hold; the coupled group with followers' delta | speed, accel, tolerance, timeout_s | bench (tL02) |
| move | n | run a saved move on the node | duration override | bench (step, ramp, sine, sweep) |
| coupled_move | n | run a saved move on the node's coupled group with the skew guard | duration override | bench (tm01, sine) |
| dwell | n | wait | duration_s | bench |
| hold | n | hold the current position in impedance mode | kp, kd | bench (tL01) |
| halt | n | end a continuous move (sweep, sine) and hold | - | bench (t001) |
| sync | n | parallel: barrier by label; timed: checkpoint | label, timeout_s | bench barrier (tm01); checkpoint simulator |
| disable | n | mode OFF and disable; the coupled group | - | bench |
| deenergize | n | disable and wait for the firmware to confirm the motor is off; the coupled group | timeout_s | bench |
| imu_connect | n | connect the VectorNav VN-100 on USB by itself (0.8.113), check its serial number, and open the Monitor on it; a setup step, put first | imu (`usb`), serial, port, baud, rate_hz, monitor | simulator (the simulated VN-100 stands in) |
| lidar_connect | n | connect the Livox Mid-360 and its IMU (0.8.103): the simulated lidar, which rides the robot at its mount, or the real one; a setup step, put after `system` | lidar (`sim` / `real` / `auto`), lidar_ip, host_ip, mount | simulator |
| imu_zero | n | zero an IMU's attitude where it sits; `imu: livox` is the lidar's IMU. An IMU a test zeroes is recorded and logged for the run (0.8.104) | imu, hold_s | bench (VN-100); simulator (Livox) |

"Proven" is where the step has passed on real hardware; the simulator (`python run_axondrive.py --sim`, and the scripts under `simulation/`) exercises every step before a bench run.

## 10. Files

| Folder | Holds |
|---|---|
| systems/ | system configurations (names, limits, move defaults, home speeds, travel overrides, couplings); templates/systemcfg.json is the blank |
| moves/ | one JSON per move (mL10, mR10 ...) |
| tests/ | one JSON per test (tm01 ...) |
| nodes.json | each unit's calibration (stops and center) keyed by serial |
| axddata/ | test reports (CSV + JSON) |
| monitor_data/ | Monitor CSV captures |
| status_logs/ | saved status logs |
| documentation/ | the Test Writer's Manual (every field of every file) and these guides |

Keep `systems/`, `moves/` and `tests/` under git; commit a test with the moves it uses.

## 11. Working practice

- Prove a move with Check and Test on the Move page before it goes in a test.
- Use the simulator for the test's structure (sync labels, node numbers, durations), then the bench.
- Keep the skew limit at the mechanism's tolerance (5 mm is the default for linears) once the bench is understood; loosen it only to diagnose.
- Save the status log with every failed run; the log has the reason the result window summarizes.
- Version: the window title and the footer of the launch menu show it; `src/__init__.py` and `src/master.py` must agree (the log warns if not).

## 12. Parameters

The **Parameters** item lists every configuration parameter - the limits, the Find Home and manual settings, the starting gains, the travel overrides, the hold-on-enable switch and the application's own settings - with its group, default, current value, saved value, units and an explanation. Pick the motor (or the application) at the top, find a parameter with the search box, and double-click its value to change it. The page of the active motor shows the change at once. **Save** writes the system configuration; **Export** and **Import** move a whole parameter set as a file. The full description is in the Parameter Manager guide.

## 13. Robots

The **Robots** item is the robot's profile: which robot the bench is (Torso Arm, A2 Biped, A2.5 Wheelbase, A3 or A3 Wheelbase, each a card with a photo and its label), its system configuration, and the motor names.

**After a connect it sets itself up.** The page opens by itself and identifies the robot from the motors found: the saved configurations whose motors fit them (same number, order, type and part). When **exactly one** fits, the robot is identified, its card chosen, the file loaded and the motors selected, with no question. When **several** fit (more than one version or make) or **none** does, it says so and waits.

**By hand**, the same two steps: **1** click the robot's card, **2** pick one of its system configurations in the panel on the right and press **Apply**. Apply loads the configuration and then **selects the motors**; the tick *Also select the motors* turns the second half off. **Assign file ...** is the alternative to the cards for a file that has no card of its own (a file from anywhere; it is copied into `systems/`). A robot with no configuration gets one with **Save as ...** then **Assign file ...**; **Unassign selected** takes the mark off.

## 14. Sensors - calibrating the robot IMU

The **Sensors** item is the robot IMU's page, laid out as QGroundControl's Sensors setup: one tab per IMU, the sensor cards on the left (**GYROSCOPE**, **ACCELEROMETER**, **ZERO ATTITUDE**, each with a circle that is filled green when calibrated, a `Calibrate` button and the date of the last calibration), the **ORIENTATION** card under them, and the live view on the right (the IMU drawn as a box with its +X, +Y, +Z arrows, the PITCH / ROLL / YAW tiles, and the action box that says what was last done to the IMU - dark green when it worked, red when it failed). An IMU is found on a selected board (its `imu__` fields) or on a USB serial adapter (a VN-100 spoken to directly: `Rescan` scans the ports; the first time the page is shown it does so by itself).

**Take the robot IMU off the robot** and calibrate it on the bench: the accelerometer calibration turns it onto its six sides and the others hold it still, which the robot cannot do. The whole procedure takes a few minutes; every result is stored in the IMU itself (its reference frame and gyro compensation, in non-volatile memory), so it holds once the IMU is back on the robot.

1. **Connect the IMU.** On the bench a VN-100 on its USB adapter appears as `/dev/ttyUSB0`; `Rescan` finds it at any baud rate (a sensor from a robot runs at 460800). Its tab reads *VectorNav VN-100 - USB /dev/ttyUSB0 @ 460800* and the status line *OK* with the stream rate. A permission error means your user is not in the `dialout` group (`sudo usermod -aG dialout $USER`, log out and in). Pick the IMU's tab if there are several.
2. **Set the orientation** (0.8.88: the block in the live view is the case as the drop-downs mount it on the robot, TOP and BOTTOM named - since 0.8.99 drawn in the robot frame as seen from behind the torso, turning with the IMU from where it was when the page first saw it; *Save orientation* writes the angles into the robot model as the IMU's mount, or *Write to IMU* stores them in the sensor - one or the other; remembered per IMU serial number from then on, and with the robot's system configuration once you press the card's **Save System Config**: it comes back in every session and with every load of that configuration). In the ORIENTATION card choose how the IMU sits on the robot with the three drop-downs - **Roll, Pitch, Yaw**, each 0 / 90 / 180 / 270 degrees - and read the compiled name under them (*Roll 180°, Yaw 90°*, `ROTATION_ROLL_180_YAW_90`; *No rotation* for 0 / 0 / 0). Press **Write to IMU**: the action box turns green. `Read from IMU` shows what the IMU holds and sets the drop-downs to it; `Verify` asks the firmware to compare the IMU's copy with the board's. Do this before the accelerometer calibration: the six sides are read through this orientation (a quarter turn in it is kept and refined, not found).
3. **Gyroscope.** Put the IMU down and press `Calibrate`: a bar and *Keep the robot IMU still* appear in the card. Do not touch it for five seconds (a move starts the timer over). The bias is stored by itself; the bar goes away, the circle fills green and the date stays under the card.
4. **Accelerometer.** Press `Calibrate`: six outlined bars appear above the live view and the live view becomes the calibration view - the IMU drawn large, as it lies, with the side it is on named under it, and the six positions listed to the right: **Lying flat, Nose up, Left side, Right side, Nose down, On its back** - the robot's sides as the IMU reports them through its stored orientation: **Nose up = the reported +X end up**, Nose down = +X down, **Left side = +Y up**, Right side = +Y down, Lying flat / On its back = top up / down (the model proven on the bench with the VN-100; a zero's tilt or an earlier fit is taken out first, so a Set zero never puts a side off). The live view draws a real IMU as the block it is - long in X, the chamfered edge at +X - so Nose up lifts the chamfer and Left / Right side stand the long side up. The simulated IMU uses the sensor's own sides instead (nose = the chamfered +Y end, left = the +X flank down); the two are separate tables in the code, so neither can put the other off. Put the IMU on each side, in any order, and hold it still: the page detects the side (its picture outlines yellow, *Hold still ... %*, the circle fills), captures it after two seconds (green, *Done*, its bar above fills solid green) and suggests the next one (outlined blue). After the sixth the orientation from step 2 is refined from the six gravity captures and stored in the IMU by itself (the zero attitude is cleared by this: set it again in step 5); the live view returns and the card reads Calibrated with its date. A poor fit (residual over 1 m/s²) is reported in red: press `Calibrate` again.
5. **Heading** (a VN-100 on USB): with motors and steel about, tick **No magnet** in the HEADING card so the magnetometer has no say in the heading (saved in the sensor; off by default, and the box shows what the sensor holds).
6. **Zero attitude.** Hold the IMU still in the pose that is to read zero (on the robot, this is the robot's reference pose) and press `Set zero`: after 1.5 seconds the sensor is zeroed in that pose (a VN-100 with its own tare command, a board-hosted IMU by folding the attitude into its reference frame), so that pose reads **pitch 0, roll 0, yaw 0** live from then on - the box in the live view then shows +X to the right, +Y toward you and +Z down - and every other pose reads relative to it. Roll and pitch are a true calibration; yaw is zeroed to the heading at that moment (on a VN-100 the heading comes from the magnetometer and gyro, so indoors near motors it can wander). Do this last.
7. **Check.** Turn the IMU in your hand: the box in the live view follows it and the tiles read the attitude from the zero. Put it back on the robot.

Each write to the IMU resets a VN-100 for about a second (the status line shows *NO DATA* and comes back). The dates of the calibrations done here are kept per IMU serial number in `axddata/imu_calibrations.json`; the calibration itself is in the IMU. With the simulator (`--sim`) a simulated VN100 is on the page the moment it opens, a bench to practice on: it comes as a plain sensor with nothing stored (No rotation) and a 1.5 degree roll error and a gyro bias that it does not know (the simulated rotary board's own IMU, a second tab after a select, is mounted yawed 90 degrees with nothing stored). The **Simulated IMU** buttons under the live view put the sensor itself on each side by its shape (Lying flat, Nose up = the chamfered +Y end up ... On its back), so each position matches the box, and pitch, roll and yaw sliders turn it; the accelerometer calibration turns it onto the six sides by itself. Set the orientation, calibrate the accelerometer, calibrate the gyroscope, turn the body with the sliders and Set zero.

## 14a. Lidars and the Livox Mid-360's IMU (0.8.101 - 0.8.106)

**Sensors** has two entries under it: **Lidars** and **IMUs**, the latter with **VN-100** (the page of section 14) and **Livox Mid-360 IMU**.

**Lidars.** Connection (`Find`, `Connect`; under `--sim` a simulated Mid-360 is connected by itself and the real one can be connected beside it - `Showing` picks which the page shows), the device card (serial number, firmware, state, temperature), CONFIGURATION (work mode, point format, scan pattern, IMU data on / off), EXTRINSICS, LIDAR ADDRESS, and the data view: the point cloud from Top / Behind / Right / Oblique, colored by distance, reflectivity or height, with the distance ahead, behind, left, right and to the ceiling. The lidar sends its data to one program at a time: close Livox Viewer first. `python tools/livox_probe.py --lidar <ip>` checks a lidar from the terminal.

**Livox Mid-360 IMU.** The same cards as the VN-100's page - gyroscope, accelerometer, zero attitude, orientation, the live view. The Mid-360 keeps no IMU settings: the calibrations, the zero and Write to IMU are kept by AxonDrive for the lidar, by its serial number. It has no magnetometer, so its heading is relative (gyro only). The IMU is read X forward, Y right, Z down - the lidar's own axes (X forward, Y left, Z up) turned half a turn about X.

**The mount.** The robot model in the system configuration holds a mount for the lidar's IMU beside the robot IMU's: `robot_model.imus.livox` (`mount_mm`, `mount_rpy_deg`). **ORIENTATION** on both IMU pages steps by 45 degrees since 0.8.103; `Save orientation` on the Livox page writes the Livox mount and leaves the VN-100's alone. Under the orientation's name two lines say what the IMU stores and what the robot model holds (0.8.106). On the torso rig the lidar is at x 0, y 1000, z -100 mm, connector along the robot's +X, rolled 45 degrees about its own X axis:

| | roll | pitch | yaw | x | y | z |
|---|---|---|---|---|---|---|
| IMU mount from level (`robot_model.imus.livox`) | 45 | 0 | 270 | 0 | 1000 | -100 |
| Lidar extrinsics in the robot frame (`lidars.livox.extrinsic`) | 135 | 0 | 180 | 0 | 1000 | -100 |

`python tools/livox_mount.py` works both rows out from such a description (`--position`, `--connector`, `--roll`, `--pitch`, `--yaw`; `--check` only prints) and writes them into the system configurations and the two RCM tests. The extrinsics are Livox's six numbers: p_robot = Rz(yaw) Ry(pitch) Rx(roll) p_lidar + (x, y, z). The lidar only stores them (`Write to lidar`); no target or test pattern is needed for one lidar. On the Lidars page `From robot model` fills them in and `Save to configuration` keeps them.

**In a test.** `lidar_connect` connects the lidar (`lidar: sim` in `t_R001_L1_L2_R3`, `real` in `t_R001_R1_L2_L3`), `imu_zero` with `imu: livox` zeroes its IMU, and the test's Monitor selection names it (`imu:serial:<the lidar's serial number>`). The Monitor uses the mount of the IMU it shows: the IMU mount boxes, the arm mode, the *mount MISMATCH* check and `Align mount`.

**Two IMUs in a run (0.8.104).** A run logs every IMU it uses: the test's IMU as `<run>_imu_monitor_<NNN>`, each other as `<run>_imu_<kind>_<serial>_monitor_<NNN>`, and the report's `imus` says which is which. **Analyze > Repeatability** names each IMU in the Source column, compares each with the same IMU of the other runs, and in its orange **compare** rows gives the difference between the two IMUs of a run - RMS, maximum and mean - on `link_pitch` / `link_roll` / `link_yaw` (the torso link's attitude in the robot frame as each IMU sees it, its mount taken out: two IMUs on one link must agree), on the size of the angular rate, and on the g force (which differs where the IMUs sit apart). The link channels are on the Monitor too (group **Link**); they need the motors' centers (Find Home).

**Unattended series (0.8.105).** The serial prompt's **Run #** runs a test that many times in a row on one unit, without the result window between runs; see Part 1. With Repeatability this is the long-run check: set Run # to 50, come back, and Analyze the last 50 runs.

**Limits for each IMU in one test (0.8.117).** A test that records both the VN-100 and the lidar's IMU can judge each on its own limits: in the test editor's **Pass / fail criteria** panel pick the metric, type the min or max, and pick the **IMU** (*test's*, usb for the VN-100, livox). The rig's test `t_R001_R1_L2_L3` does this: it connects both IMUs itself, and the lidar's limit is the VN-100's scaled by the two IMUs' distances from the hip (the lidar sits 200 mm lower, so the same rotation moves it less). The report shows a g-force table for each IMU. The test connects and zeroes both IMUs before it connects the motors, and the Monitor shows a tab for each IMU, including a lidar connected after the Monitor opened (0.8.118).

## 15. The Monitor's IMU tabs

The Monitor (the launch menu's or the sidebar's **Monitor**, always its own window beside the application window since 0.8.80; **Analyze** opens the step-response analysis of a run since 0.8.81) is one display for every source: its tabs are the motors, **All motors** and every IMU the Sensors page knows - a board's, a VN-100 on USB or the simulated one (**Rescan IMUs** asks it again; the Sensors page's **Monitor this IMU** button opens the Monitor on the IMU of its tab). The buttons above the signal list keep it short: each lists one group of the source's signals and ticks nothing, **All** lists every one. An IMU's tab records it the moment it is picked (the recording belongs to the application and goes on while a motor is shown) and plots its channels on the strip chart, ticked by group on the left: the **zero-corrected attitude** (pitch, roll, yaw as the IMU reports them, through its stored frame), the **calibrated-not-zeroed** attitude (the zero taken back out; the accelerometer calibration records its frame for this), the **raw** attitude in the sensor's own axes; the **angular velocity** (the rate as read) and the **angular acceleration** (its slope over a few samples) as two groups; the acceleration as read; the **g force** per axis and of the vector, gravity included (the accelerometer's reading in g, 1 g on z at rest) and gravity removed (the linear part, 0 at rest); and the linear acceleration, **velocity** and **position** estimates in the world frame (x forward, y right, z down), a dead reckoning from the reported attitude. While the IMU is still the velocity is held at zero and the bias follows the reading, so a stationary IMU does not wander; in the **shaker (vibration)** mode, the default, the velocity and position leak back toward zero (0.3 s), so a vibration above about 2 Hz shows at its amplitude about the origin; **free (dead reckoning)** integrates plainly and drifts. Press **Reset track** with the IMU still right before a run (the bias is measured over the next half second). A **3-D track** beside the chart draws the position estimate as a path at full resolution in the robot frame (X right, Y up, Z out of the front of the torso), turned with the right mouse button held and snapped to the six orthogonal views or the Home view by the buttons under it (0.8.83); its coordinates are the robot frame's (X right, Y up, Z out of the back - right-handed), the origin at the hip rotary's center, so the track sits where the IMU is (Re-zero at home draws it from the home position instead; 0.8.84); the view pans with the scrollbars or the left button and turns about its center with the right (0.8.85); **Save track** writes it to `tracks/` in the Settings page's format, and **Align mount** on the IMU row measures how the IMU sits on its link from a Find Home All; the **table under the chart** is the shaker table's: X, Y, Z and the vector, instantaneous / minimum / maximum / average, gravity included and removed, since the last Reset. The toolbar's icon buttons - Stop / Run plot, Newest, Zoom in / out, the X window, Clear plots, Save CSV - work as for the motors; **Save CSV** writes every channel of the two minutes kept. **Save Config** writes the Monitor's selection (the source, the group, the signals, the window, the track mode and lever) into the system configuration, and a loaded configuration brings it back; the test editor's **Monitor while the test runs** panel takes the same selection into a test, which applies it when it runs (over the configuration's) and records the IMU it names even with no Monitor open. Angles and rates are shown in the Settings page's angle unit (deg / rad, the Units button toggles it) and the velocity and position estimates in its length unit (mm / in); the CSV columns carry the unit.

For a joint test (the RCM fixture) pick the **arm (attitude x lever)** track mode and enter the lever from the joint to the IMU in mm: the track is then the IMU's arc, repeatable move for move. A test can judge itself on this analysis: its **Pass / fail criteria** (the editor's panel) bound the g-force figures, the attitude and the step response of the IMU's attitude over the test's step moves (see the Test Writers Manual, 4.5); `tS_R001` and `tS_L001` are the rotary and linear step tests; in the simulator the rotary's IMU rides on the motor while a test runs, so `tS_R001` can be rehearsed there with the board IMU's tab picked on the Monitor (or named in the test's Monitor selection). Every run with an IMU being recorded leaves its IMU samples in `imu_data/<date_time>-<test>.ulg` (ULog, the PX4 log format: open it in Flight Review or PlotJuggler) and `.csv` - the file to share when a track or an analysis looks wrong. For a shaker run: put the IMU on the table, pick its tab on the Monitor, press Reset while the table is still (or start the test with an `imu_zero` step, which zeroes the IMU and resets the track, and put an `imu_track_clear` step after the home so the track and the statistics cover the moves under test only), start the table, read the gravity-removed table's maximum and minimum per axis and the vector's maximum, and Save CSV for the record.
