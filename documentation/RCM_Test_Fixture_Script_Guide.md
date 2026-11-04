# AxonDrive RCM Test Fixture - Test Script Guide

*How the RCM tester test (tm01) is built: the bench network, the coupled-motor configuration, the two moves, every test step, and what to change to make a new test. AxonDrive 0.7.2, October 2026.*

## 1. What the fixture does

The RCM test fixture drives three Apptronik Axon actuators from one laptop at the same time: two PB320 linear actuators that are mechanically coupled (ML_001 and ML_002) and one RB430 rotary actuator (MR_003). The test, `tests/tm01.json`, puts every motor through the same sequence - enable, find the end stops, wait for the others, run a sine wave for 30 seconds, de-energize - and reports PASS only when every step on every motor passed. The sine waves start together, and the two linears are kept in step by the coupled-group machinery. The purpose is to exercise an RCM (its cables and connections) with repeatable, simultaneous motion while AxonDrive watches the EtherCAT link (cycle time, WKC misses, link loss) and the drives (faults, skew).

## 2. The network

AxonDrive is an EtherCAT master. Each Axon is an EtherCAT slave. On the RCM bench there is **one Ethernet interface (NIC) per actuator**, and AxonDrive opens one master per NIC:

| Motor | Part | Interface | Adapter |
|---|---|---|---|
| ML_001 | PB320 linear, firmware 1.7 | enp129s0 | built-in |
| ML_002 | PB320 linear, firmware 1.7 | enx00e04cbc720a | RTL8153 USB |
| MR_003 | RB430 rotary, firmware 3.0 | enxd8d090363196 | RTL8153 USB |

Rules that matter:

- **Never put a switch in an EtherCAT path.** A switch is not an EtherCAT device; AxonDrive has seen one motor twice through a switch. Cable each NIC directly to its motor (or chain motors on one NIC: EtherCAT slaves daisy-chain, port out to port in).
- **Raw Ethernet needs privileges.** pysoem opens the NIC as a raw socket; the launcher runs with the capability set, or run as root. Nothing else may own the NIC (no IP configuration, no NetworkManager control on those interfaces).
- **One master per NIC means one cyclic exchange per NIC**, each at 400 Hz with its own deadman. The header shows the active motor's cycle count, WKC misses and cycle time; a WKC miss is a lost or late frame and is the first symptom of a cable or connector fault, which is what this fixture is for.
- The **Davicom DM9601** USB adapter is too slow for a cyclic exchange; use RTL8153-class adapters.
- Interfaces are ticked on the Connect page. The ticks are remembered between runs; the `system` test step can also tick them by name (`params.interfaces`).

Two Axon firmware generations are on the bench. The RB430 speaks the 3.0 interface (CiA 402 control word over the PDO). The PB320 units speak the 1.7 interface, where the mode is set through an SDO service and `parameters_updated`; AxonDrive detects the interface from the object dictionary at Select and handles each. The one behaviour to know: a 1.7 drive's enable handshake begins with an OFF, so an already-enabled 1.7 drive is never re-enabled by a test step (the step reports "already operation-enabled").

## 3. The system configuration

`systems/mich_bench_1.json` holds everything about this bench that is not in the firmware: motor ids and names, per-motor software limits, per-motor move defaults, Find Home speeds, travel overrides, and the coupling. It is matched against what Connect discovers (motor count, order and type) before it is accepted.

### 3.1 Motor ids

Motors are numbered across every bus in discovery order: `ML_001`, `ML_002`, `MR_003` (L = linear, R = rotary). Test steps address motors by **node number** - 1, 2, 3 in that same order. The ids and names are shown next to the node number everywhere in the GUI.

### 3.2 Limits (per motor)

The ceilings AxonDrive enforces every cycle, in SI. Rotary limits are N m, N m/rad; linear limits are N, N/m - a hundred times larger, and AxonDrive refuses a set of the wrong scale.

| Limit | ML_001 / ML_002 | MR_003 |
|---|---|---|
| max velocity | 0.06 m/s (60 mm/s) | 1.047 rad/s (60 deg/s) |
| max effort (feed-forward) | 100 N | 5 N m |
| max Kp / max Kd | 50000 N/m / 1000 N s/m | 200 N m/rad / 5 N m s/rad |
| position window from the enable point | 0.0741 m (the absolute stroke) | 3.49 rad (200 deg) |
| max motor current | 3 A | 3 A |
| max spring force (Kp x error) | 200 N | 8 N m |

Every motor receives its limits at Select (from the configuration, else the specification defaults for its type), so a test never runs on the wrong set.

### 3.3 The coupling

```json
"couplings": { "A": { "skew": 11.0 } }
```
with `"group": "A"` on ML_001 and ML_002. Group A means:

- The two move together: a manual move, Find Home, Go Home, Enable, Disable and Fault reset on either one acts on both; a `coupled_move` step runs a move on the group.
- **Leader and followers.** The first member in discovery order (ML_001) leads; ML_002 follows. A follower can carry a *position delta* (a constant offset from the leader, measured from each motor's center) and a *phase* (how long after the leader it repeats each target, which shifts a sine or sweep in time). Both are 0 on this bench.
- **Skew limit, 11 mm.** The guard measures *unintended* skew - the difference between the follower's and the leader's tracking errors, so delta and phase do not count - and disables both when it is exceeded. It also disables the rest of the group when any member faults, is disabled, E-stops or loses its link. During a Find Home the guard only watches, because each motor runs to its own stops.
- Groups are set on the Select page (click the COUPLED cell: `-` A B C ...), the skew and the followers' delta and phase on the Move page under the coupling bar, and all of it is saved by Save System Config.

## 4. The two moves

A move is a JSON file in `moves/`; it is motor-type specific but not motor specific, so one linear move serves both linears.

### 4.1 mL10 - RCM sine +/-10 mm, 4 s period, 30 s (linear)

| Field | Value | Meaning |
|---|---|---|
| kind | sine | position = center + amplitude x sin(2 pi t / period) |
| motor_type / units | linear / mm | positions in mm from the node's center |
| amplitude / period_s | 10 mm / 4 s | peak velocity 2 pi x 10 / 4 = 15.7 mm/s, under the 60 mm/s limit |
| plus_limit / minus_limit | 30 / 30 mm | checked against half the working stroke (34.5 mm) and the position window |
| kp / kd | 20000 N/m / 300 N s/m | the impedance gains while the move runs |
| completion / timeout_s | continuous / 30 | a continuous move runs for its timeout, then holds; the test step's duration overrides the 30 |
| phase_s | 0 | a non-zero value here would replace the group's configured phase for this move |

### 4.2 mR10 - RCM sine +/-10 deg, 4 s period, 30 s (rotary)

Same shape in degrees: amplitude 10 deg, period 4 s (peak 15.7 deg/s against a 60 deg/s limit), limits +/-90 deg, Kp 150 N m/rad, Kd 1.25, continuous, 30 s.

Both moves pass every C-check (the Move page's Check) for their motors, including the group check that runs the linear move against ML_002's limits as well as ML_001's.

A sine is always about the node's **center**, which is why every motor runs `find_center` first. Without a center the move is refused.

## 5. The test, step by step

`tests/tm01.json` is a **parallel** test: one sequential list per node, the lists running at the same time.

| # | Node | Step | What happens |
|---|---|---|---|
| 1 | 1 | system (mich_bench_1.json) | connects every ticked interface, loads the configuration, selects every motor; runs before any list starts; needed when the test starts from a cold window; proven Oct 30 (PASS, 56.5 s) |
| 2 | 1 | enable | enables ML_001 and, because it is in group A, ML_002; a member already enabled is left alone |
| 3 | 1 | find_center (fast 40, slow 8, slow_zone 4 mm/s) | both linears search for their own end stops at the same time, record them and their centers, and return to center; the group guard watches but does not trip |
| 4 | 1 | sync "go" (timeout 120 s) | barrier: node 1's list waits here until node 3's list arrives at its own "go" |
| 5 | 1 | coupled_move mL10, duration 30 s | ML_001 runs the sine; ML_002 mirrors its targets every 5 ms (plus its delta and phase); the skew guard is live; 30 s |
| 6 | 1 | deenergize | mode OFF and voltage off on both linears, confirmed by the firmware |
| 7 | 3 | enable | MR_003 |
| 8 | 3 | find_center (fast 30, slow 10, slow_zone 8 deg/s) | finds the two stops 200 deg apart, returns to center |
| 9 | 3 | sync "go" | the other side of the barrier |
| 10 | 3 | move mR10, duration 30 s | the rotary sine |
| 11 | 3 | deenergize | MR_003 |

Timing: the two lists reach "go" when their Find Home finishes (the linears about 9 s, the rotary about 17 s), the barrier releases both within a few milliseconds of each other, the three sines run for 30 s together, and the test ends when the slower list de-energizes. PASS means every step passed; one FAIL fails the test and the rest of that node's list is skipped.

The result is written to `axddata/<timestamp>-tm01-...csv` and `.json`: a header block (test, DUT, serial, start, duration) and one row per step with its timing and detail. The result window shows the failed steps with their measured values.

## 6. Making a new test or changing this one

1. **Moves first.** On the Move page with the right motor's tab showing, set the fields, press Check (every line must PASS, including the group lines), Test to see it run, Save. Linear and rotary moves are separate files. The move's `timeout_s` is its default duration; a step can override it.
2. **Steps.** Test page, New (or Edit). Pick the type: *sequential* for one motor, *parallel* for several motors each with its own list, *timed* for a schedule on one clock. Drag steps from the palette; set each step's node; for a move or coupled move set its duration; for a sync set its label (the same label on every node that must meet there).
3. **Coupled groups** need no special steps except `coupled_move`: enable, find_center, home, disable and deenergize on any member act on the group.
4. **Ids.** Save assigns the id: `t` for rotary single-axis, `tL` for linear single-axis, `tm` for anything that touches more than one node or uses a coupled move. Copy a test with Export/Import if you want a variant.
5. **Cold start.** Put a `system` step first (with `config` naming the configuration) if the test must run from a fresh window in user mode; leave it out if the operator connects by hand.
6. **Edit the JSON directly** when that is quicker; the Test page's Refresh picks it up. `documentation/TEST_WRITERS_MANUAL.md` documents every field.

Things that commonly go wrong, and the message you will see: a move whose limits exceed half the stroke (Check C-14), a sine without a center (`find_center` first), a step on a node whose drive is not enabled ("drive is not enabled"), a sync label present on one node only ("unknown sync label" or "did not arrive"), and a Find Home on a motor whose Max Kp is on the wrong scale ("Find Home cannot push").
