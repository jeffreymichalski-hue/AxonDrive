# AxonDrive Training, Part 2 - Developing Tests (Developer Mode)

*For engineers who connect the bench, configure motors, define moves and write tests. Assumes Part 1. AxonDrive 0.7.2, October 2026.*

## 1. The seven pages

Developer mode shows the whole wizard: **1 Connect, 2 Select, 3 Limits, 4 Enable, 5 Move, 6 Test, 7 Monitor**. Work left to right the first time; after that any page can be used on its own. Back / Next step through them.

## 2. Connect

Tick the Ethernet interfaces that have motors on them (or the simulator box for simulated motors) and press **Connect**. One EtherCAT master opens per ticked interface and scans its bus. The slave table lists every device per bus with its node type, motor type (from the firmware), hardware version and identity. Below it, each motor found gets an id (`ML_001`, `MR_003`: counted across buses in discovery order) and a name box; **Apply names**. The **System config** dropdown lists the files in `systems/`; **Load** reads one and matches it against the discovery (count, order, type) before accepting it; **Save system config** / **Save as ...** write the current names, limits, move defaults, home speeds and couplings. "[unsaved changes]" in orange means a Save is pending.

## 3. Select

Tick the motors to use (SELECT column), rename (double-click), and put mechanically coupled motors of one type in a group by clicking the **COUPLED** cell (`[ - ]` -> `[ A ]` -> `[ B ]` ...). Press **Select and Read Node Information**: each motor's object dictionary, PDO layout and fixed-point scales are read, its cyclic exchange starts, and it gets a tab showing its interface table. The green text beside the button reports progress and "done". Every motor receives its limits here, from the configuration or the specification defaults for its type.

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
| system | any | connect every ticked interface, load a system configuration, select every motor; runs before the lists in a parallel/timed test | config (file in systems/), interfaces (optional list) | bench (tm01, Oct 30: PASS in 56.5 s from a cold window) |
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
- Version: the header shows it; `src/__init__.py` and `src/master.py` must agree (the log warns if not).
