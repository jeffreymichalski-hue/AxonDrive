# AxonDrive

A lightweight EtherCAT master for the Apptronik **RB430 Axon 6.2** rotary actuator:
Python, `pysoem` (the SOEM binding) and Tk. Built in the AESCANS style — a numbered
step list on the left, one panel per step, a log at the bottom, and an E-STOP that is
always on screen.

```
run_axondrive.py           launcher
axondrive/axon_defs.py     constants lifted from the firmware (modes, control/status words,
                           fault bits, slow-comm ids, fixed-point group rule, fallback PDO tables)
axondrive/codec.py         PDO layout, fixed-point scaling, encode/decode, 0x1600/0x1A00 parsing
axondrive/master.py        AxonMaster: 400 Hz cyclic thread, CiA 402 sequencer, safety clamps,
                           pysoem backend and a simulator backend
axondrive/gui.py           the Tk application
simulation/test_codec.py        codec tests and a headless enable-and-move run against the simulator
```

## Install

```
python3 -m venv venv && . venv/bin/activate
pip install pysoem
sudo apt install python3-tk            # Debian/Ubuntu, if Tk is missing
```

EtherCAT needs raw sockets. Either run as root or grant the capability once:

```
sudo setcap cap_net_raw,cap_net_admin+eip $(readlink -f $(which python3))
```

## Run

```
python run_axondrive.py --sim     # no hardware: a one-joint Axon stand-in
python run_axondrive.py           # real bus
```

Steps: **1 Connect** (opens the laptop's native Ethernet port — set `AXONDRIVE_IF=<name>` to force another — scans the bus and lists the slaves; 20 s timeout) → **2 Select Axon** (reads the PDO mapping and the
fixed-point shift/step services by SDO, maps the process image, takes the slave to OP and
starts the 400 Hz exchange) → **3 Limits** → **4 Enable** → **5 Move** → **6 Monitor**.

The run order follows the firmware: the actuator comes up in *switch-on-disabled*, the
master walks it through Shutdown → Switch On → Enable Operation with the control word,
and only then does a control mode do anything.

## What it speaks

* **PDO layout** is read from the slave's 0x1A00/0x1600 mapping and the object dictionary,
  so the debug build (120/22 bytes) and the FAST_COMMS production build (18/16 bytes) both
  work. If the SDO-info service is unavailable the built-in tables for HW 6.2 are used.
* **Fixed-point fields** are scaled with the `fixed_point__<group>__shift/__step` services
  the firmware publishes, using the same group rule as `axon_fixed_point.cpp`.
* **Slow-comm mux** is demultiplexed into `slow:bus_voltage__fxp_v`, `slow:diag__mode`,
  the temperatures and so on.
* **Modes:** ACTUATOR_IMPEDANCE (position, velocity, τ_ff, Kp, Kd), ACTUATOR_VELOCITY,
  ACTUATOR_EFFORT, MOTOR_CURRENT.

## Safety, enforced in the master thread (not the GUI)

| Rule | Behaviour |
|---|---|
| Command clamps | velocity, effort, Kp, Kd, motor current, and a position window around the enable point |
| Deadman | the GUI must `kick()` every 0.5 s, otherwise quick stop |
| WKC watchdog | 4 consecutive bad working counters → quick stop |
| E-STOP | control word Quick Stop, mode OFF, all targets zero |
| Parameter writes | refused while operation is enabled |
| Enable | leaves the joint *floating*: impedance with Kp = Kd = 0, τ_ff = 0, at the current position |

## Two things to know about Axon 6.x

1. **The CiA 402 status word is not published.** `g_state.status_word` is written by the
   firmware FSM but mapped to neither a PDO nor a service. The master therefore times each
   control-word step (30 ms) and confirms the outcome from `diag__status_0__x`: the
   MOTOR_DISABLED bit clears once operation is enabled with a non-OFF mode; any bit in
   `diag__faults_0__x` means fault. `slow:diag__mode` confirms the mode that took.
2. **Dropping to SAFEOP does not stop the actuator** (deck finding D51), so this master
   never steps the slave down while enabled; it disables with the control word first.

## First bench test

1. Motor free to turn, nothing attached, bus voltage on, E-STOP within reach.
2. `--sim` first: walk all seven steps, watch the chart, press E-STOP.
3. Hardware: Scan → Select → check the layout table shows the expected fields and the
   scales log sensible shift/step values (position step ≈ 1.2e-4 rad on the default limits).
4. Limits: velocity 0.3 rad/s, effort 2 N m, Kp 20, Kd 0.5, window 0.3 rad.
5. Enable: state should read *operation enabled*, `mode reported: ACTUATOR_IMPEDANCE`,
   joint floating. If it reads *fault*, the fault list says why; Fault reset retries.
6. Move: *Hold here*, then jog with 0.1 rad/s, then a 0.05 rad sine with a 4 s period.
   The chart's position trace should follow the command and the current trace stay small.

## Moves and tests (0.2)

```
moves/        one JSON per move   (motion.py: Move, calculator)
tests/        one JSON per test   (testplan.py: Test, Step, TestEngine)
nodes.json    per-node calibration: center, end stops, gear ratio
test_results/ one JSON per run with pass/fail per step
```

A **move** has a `move_id`, a name, a kind (hold, step, ramp, sine, sweep, find_center, dwell),
degrees at the output for rotary (mm for linear), **limits as +/- from the node's center**, speed /
acceleration / amplitude / period, gains, and a completion rule: `timed` (within tolerance before the
timeout, else FAIL) or `continuous` (runs for the timeout then holds). The **calculator** on the Move
page estimates time, peak velocity, torque, motor and bus current from an actuator model and flags
every AxonDrive clamp the move would hit.

A **test** is a list of primitives (connect, select, limits, enable, find_center, move, dwell, hold,
halt, disable), each with a node, run `sequential`, `parallel` or `timed` (per-step start offsets).
The Test page lists tests, runs them with live per-step status, and writes a result file. Developer
mode adds New / Edit / Delete and the builder: palette on the left, sequence on the right.

**Mode** button in the header toggles Developer (all pages) and User (Test and Monitor only).

## Not done yet

* Distributed-clock sync is not configured (the 6.x firmware does not use SYNC0).
* Only one Axon is driven at a time; the scan lists all slaves. Steps carry a node number so tests
  do not change when a second actuator is added.
* The test builder adds and reorders steps with buttons; drag-and-drop is planned.
* Hardware runs have not been performed by the author; the simulator exercised the full path.
