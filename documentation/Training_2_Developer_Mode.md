# AxonDrive Training, Part 2 - Developing Tests (Developer Mode)

*For engineers who connect the bench, configure motors, define moves and write tests. Assumes Part 1. AxonDrive 0.8.21, November 2026.*

## 1. The Configure sidebar

Choose **Configure** on the launch screen. The application opens as a window inside the launch frame: move it by its title bar, resize it by its edges, use the square icon to fit it to the frame, and the house icon to go back to the launch screen (the bus stays open). The Connected / Disconnected banner at the top right of the frame follows what you do on the Connect and Select pages.

Down the left is the sidebar, in the style of QGroundControl's Vehicle Configuration: **Overview, Connection, Robots, Select, Motors, Sensors, Battery, Collision, Failsafes, Failure Injection, Drive Modes, Joystick, Radio, Return & Dock**, a divider, then **Parameters, Firmware, Test** and **Monitor**. The box above it, *Search configuration...*, filters it. The pages this guide describes are these:

| Section of this guide | Where it is in the sidebar |
|---|---|
| 2. Connect | **Connection** |
| 3. Select | **Select** |
| 4. Limits | **Failsafes** (the page is titled "Failsafes - the software limits") |
| 5. Enable, 6. Move | **Motors**, tabs Enable and Move |
| 7. Test editor and the test steps | **Test** |
| the Monitor page (Training, Part 1) | **Monitor** |
| 12. Parameters | **Parameters** |
| 13. Robots | **Robots** |

Work through Connection, Select, Failsafes and Motors left to right the first time; after that any page can be used on its own. **F1** opens this help at the page you are on. [The Configure Window](50_configure.md) describes every item, what works today and what is planned.

## 2. Connect

Tick the Ethernet interfaces that have motors on them (or the simulator box for simulated motors) and press **Connect**. One EtherCAT master opens per ticked interface and scans its bus. The slave table lists every device per bus with its node type, motor type (from the firmware), hardware version and identity; each motor found gets an id (`ML_001`, `MR_003`: counted across buses in discovery order). This page only connects. The motor names and the system configuration controls (**Apply names**, the **System config** box with **Load** and **Browse ...**, **Save system config**, **Save as ...**) are on the **Robots** page, which opens by itself when the scan ends.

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

**By hand**, the same three steps: **1** click the robot's card, **2** pick one of its system configurations in the panel on the right, **3** press **Apply**. Apply loads the configuration and then **selects the motors** (the work of the Select page); the tick *Also select the motors* turns the second half off, and **Select motors** does it on its own. **Load file ...** is the alternative to the cards: any system configuration file, for a version or make that has no card of its own. **Save current as new ...** saves the configuration on the bench for the chosen robot, and **Assign file ...** marks an existing file in `systems/`. The robot is stored in the configuration file as `"robot"`. The motor names and the System config / Save controls are at the foot of the page. The Robots guide has the details.
