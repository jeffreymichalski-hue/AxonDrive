# AxonDrive Architecture Comparison

Nov 27, 2026 · @Jeffrey Michalski

AxonDrive's run-to-run variability in `--sim` is host timing, not the motors: every stall of the one Python process freezes the simulated plant while the sine command keeps going. The current design is at its ceiling at three actuators and 400 Hz; the planned path to joints, limbs and whole body at 1 kHz needs the real-time core split out of the GUI process. The six-bus, process-per-bus, shared-memory architecture is sound with four refinements: a configurable bus count, one clock, simulation at the slave level, and ordinary Ethernet kept outside the real-time loop. Onboard, a Jetson AGX Thor carries perception and the whole-body loop, a six-port real-time I/O computer carries the EtherCAT masters, and PTP over the switch keeps them on one clock; the development station is a desktop with six NICs, not a laptop.

## What the runs showed

Nothing random is switched on: the simulated plant is a fixed mass-spring-damper, the simulated VN-100 has zero noise and a perfect mount, the motor-board IMU model (which does carry noise) is left out under `--sim`, and moves and tests are pure functions of the clock. The only run-to-run difference is when the host's threads get to run. The simulator is unusually sensitive to that: the plant advances a fixed 2.5 ms per bus cycle and a starved cycle thread never catches up, so a host stall is a hole in simulated time while the sine command, generated on the wall clock, keeps going. Real drives do not share this failure: firmware keeps closing the loop on the last command.

| Run | What stalled | Duration | Effect |
| --- | --- | --- | --- |
| 017 | Recorder copying each master's history under the bus lock, every second (walked the 48,000-sample ring from the front) | 100-150 ms per bus, staggered | Member whose bus stood still fell 5 mm behind: pair skew FAIL. Fixed in 0.8.100 |
| 020 | Whole process, during the sine | 0.3 s | Command jumped 3.6 mm; read as 13 mm tracking error. Fixed in 0.8.100/101 (measure against the command the drive had; sine resumes where it stopped) |
| 022 | 3-D track redraw on the GUI thread, during the sine | 0.4-0.5 s | Command jumped 13 mm, 220 mm/s catch-up: FAIL. Resume-after-stall covers it; the redraw cost remains |
| 018-022 | Params change-badge refresh re-reading settings from disk during a test | 0.8-1.3 s | GUI stall; bus effect not yet measured |
| all | Lost bus cycles even in clean stretches | 385-387 Hz of 400 | Simulated time runs about 3.5 % slow |

The repeatability table confirms it from the other side: peak amplitudes agree across runs to 0.06 mm (ML\_001) and 1e-5 rad (MR\_003); the deviations (28.6 mm, 14 deg) are phase shifts from stalls, not shape differences. The open question is why a GUI-thread stall stops the bus threads too (Tk releases the interpreter during its work); 0.8.101 logs where every thread stood at each stall to answer it.

## Options compared

The split (a compiled real-time core in its own process, Python kept for everything else) is the only option that makes the simulator deterministic and scales past one joint; the others are cheaper and buy time.

| Option | What it fixes | What it leaves | Effort | Verdict |
| --- | --- | --- | --- | --- |
| A1a. Fewer visual elements during a test (no 3-D redraw in a sine step, no Params badge refresh, status strip at 1 Hz, plots at 5 Hz) | The measured 0.3-1.3 s stalls, which are all drawing or bookkeeping on the GUI thread | One interpreter lock; 385 Hz cadence improves but is not guaranteed | Days | Do first |
| A1b. Thread priorities, shorter interpreter switch interval (5 ms to 1 ms) | Faster handoff when stalls are many short Python steps | Nothing if a stall is one long C call; CPython has no thread priority | Hours | Experiment, after the thread dump says which |
| A2. Core pinning, SCHED\_FIFO, performance governor | Interference from other processes and frequency scaling; needed on the rig for the SOEM cycle anyway | Contention inside the process, which is where the stalls are | Days, needs root | Hygiene on the rig; not a fix for `--sim` |
| A3a. GPU graphics | Nothing: the cost is building thousands of Tk canvas items in Python, not rasterizing them | Everything | Weeks, a rewrite of the track view | No |
| A3b. Track rendered to one image off-thread | The GUI thread's draw cost drops to one blit | The interpreter lock | Days | Reasonable interim, superseded by the split |
| A4. Faster desktop instead of the laptop | Every stall shrinks proportionally (the same redraw math runs about 10x faster elsewhere); likely under the thresholds today | The architecture; the rig has the same one with real drives | Hardware | Try if one is at hand; not the strategy |
| S. Split: compiled core (EtherCAT master, simulated plant, setpoint generators, history ring, binary recorder) in its own process; Python GUI as a 50-100 Hz client | Determinism: the GUI cannot starve the plant or the bus; 1 kHz; multi-bus; binary logging; the path to joints, limbs and whole body | GUI, tests, analysis unchanged (about 20,000 of 24,000 lines) | 2-4 weeks to a working `--sim` core with the test suite passing | The strategy |
| R. Rewrite the whole application in Rust or C | The same as S | Months re-creating a GUI, test editor, help and analysis that already work and are not on the real-time path | Months | No |

## Target architecture

![target architecture: clock, bus processes, physics, shared memory, GUI](images/architecture.png)

The clock process owns the cycle; each bus process waits for the tick, exchanges one frame on its NIC and publishes the PDO image to shared memory; real drives and the physics process sit behind the same PDO image, so nothing above it knows which world it is in; the Python GUI reads shared memory at 50-100 Hz and ordinary Ethernet carries only non-real-time traffic.

## Scale targets

The control loop runs in Axon firmware; the host generates setpoints, logs and analyzes. In a compiled core, setpoints plus one PDO exchange cost a few microseconds per actuator per cycle, so 40 actuators at 1 kHz is about 10 % of one core. Telemetry is about 300 B per actuator-sample (77 fields) and 45 fields per IMU sample; it is fine in binary and dies in CSV at the joint stage. Kinematics of a 40-joint tree with 20 IMU poses is microseconds compiled. Analysis and learning run offline on logs with numpy, polars or torch, where Python stays.

| Stage | Scope | Rate | Telemetry | Needs |
| --- | --- | --- | --- | --- |
| Now | Torso fixture: 2 linear + 1 rotary, 1 IMU | 400 Hz | about 1 MB/s, CSV | Nothing; at the ceiling |
| 1 | One joint: 3-5 actuators, 2-3 IMUs | 1 kHz | about 2 MB/s | The core split, binary logs, kinematic tree, SCHED\_FIFO on an isolated core |
| 2 | A limb: about 10 actuators, several IMUs, 2+ buses | 1 kHz | about 4 MB/s | Multi-bus core (one real-time thread or process per NIC), per-joint views |
| 3 | Whole body: 30-40 actuators, about 20 IMUs | 1 kHz | about 15 MB/s, 50 GB/h | Same core on a desktop with isolated cores; a multibody physics process; offline analysis on a GPU box |

What stays as it is: test and move definitions and editor, coupled groups and sync, run folders and naming, repeatability and the Analyze page, track files, help, serial dialog, fleet link. What changes: `master.py` and the `runner.py` inner loops and `SimBackend` become the core; the kinematic chain becomes a tree (joints, links, sensor mounts); per-motor Monitor tabs become per-joint views with every IMU drawn where the model puts it and model-versus-sensor residuals as the diagnostic; the recorder becomes core-side binary with decimated streams to the GUI.

## Compute platform

Two computers do different jobs, and the same split that fixes the simulator fixes both. The **development and test station** runs the Python application (GUI, test editor, analysis, repeatability), the compiled real-time core with one process per EtherCAT network, the simulated plant, and the self-test suites against fixtures; it is x86, on the bench, with as many NICs as there are networks. The **onboard runtime** runs the robot: perception and planning on a GPU computer, and the six EtherCAT masters plus the 1 kHz whole-body setpoint loop on a real-time I/O computer. Python has no place in either real-time path; it drives tests, reads shared memory at 50-100 Hz and analyzes logs, and that is where its performance requirements come from.

What the real-time path costs, per network at 1 kHz: one frame of 1-2 kB for 6-8 actuators (about 10 % of a 100 Mbit/s line, 0.1-0.2 ms of frame and propagation), one PDO exchange and the setpoint arithmetic in a compiled core, a few microseconds of CPU per cycle. Six networks need six Ethernet MACs with raw-socket access and six isolated cores (or one core per two networks), not six computers. The whole-body loop that consumes all six PDO images and produces all setpoints is the robot's own controller, at 1 kHz, on one more isolated core. What the Python side costs: a fast single thread (Tk and the analysis are single-threaded), memory for logs (a whole-body hour is 50 GB in binary), and many cores only for parallel analysis and the test suite.

## Jetson AGX Thor: sufficient for perception and the whole-body loop, not for six EtherCAT ports

From the published specifications: the Jetson T5000 module carries a 14-core Arm Neoverse V3AE CPU, a 2560-core Blackwell GPU rated at 2,070 FP4 TFLOPS (sparse), 128 GB of LPDDR5X at 273 GB/s, 4x 25GbE on the module, and 40-130 W; the developer kit exposes one 5GbE RJ45, a QSFP28 with the 4x 25GbE for Holoscan Sensor Bridge cameras, an M.2 PCIe Gen5 x4 slot holding the 1 TB SSD, two USB-A and two USB-C, at $3,499 ([CNX Software](https://www.cnx-software.com/2025/08/19/3499-nvidia-jetson-agx-thor-developer-kit-2070-tops-jetson-t5000-som-for-robotics-and-edge-ai/?amp=1)). JetPack 7.0 (Jetson Linux 38.2) is Ubuntu 24.04 on kernel 6.8 with PREEMPT\_RT support, IEEE 1588 PTP and NVIDIA Time Sync, and GMSL 2/3 camera support ([Advantech](https://docs.aim-linux.advantech.com/blog/nvidia-jetpack-70-jetson-thor)).

| Need | Thor | Verdict |
| --- | --- | --- |
| Whole-body setpoint loop, 1 kHz, 40 actuators | 14 Neoverse cores, PREEMPT\_RT in JetPack 7; a few isolated cores hold 1 kHz with tens of microseconds of jitter | Sufficient |
| Six EtherCAT networks | One RJ45 on the developer kit; the 4x 25GbE serve the QSFP sensor bridge, not six raw ports; one M.2 Gen5 x4 slot is the only PCIe | Not on the developer kit: one network, yes; six need a custom carrier with a PCIe switch and NICs, or a separate I/O computer |
| Stereo depth for three pairs, VLA or policy models, lidar | 2,070 FP4 TFLOPS, 128 GB; 6x 4Kp60 encode | Sufficient with a wide margin; this is what it is for |
| Sensor ingest | GMSL 2/3 through a carrier, Holoscan Sensor Bridge on the QSFP, 5GbE for PoE sensors through a switch | Sufficient |
| Logging 15 MB/s whole-body telemetry plus sensor streams | 1 TB NVMe Gen5 on the kit | Sufficient for a session; an external NVMe or the switch to the station for a shift |
| Power on a humanoid | 40-130 W | Acceptable; the I/O computer adds 15-40 W |

So: **one Thor is the onboard brain and can also be the whole-body controller; it is not the six-port EtherCAT master.** On the bench a Thor developer kit runs one network on its RJ45 (EtherCAT negotiates 100 Mbit/s on a 5GbE port), which is exactly the robot's present single-bus configuration and makes the kit a legitimate hardware-in-the-loop target today.

## Six networks: one real-time I/O computer, not six embedded computers

A dedicated computer per EtherCAT network is not required by the compute load - a limb network costs a few percent of one core - and it costs what matters most: six clocks to reconcile, six software images to keep identical, six places to log. The recommended onboard form is **one real-time I/O computer with six Ethernet ports** (an industrial x86 with Intel i210/i225/i350-class NICs, or a Thor on a custom carrier with a PCIe switch behind it), running six bus processes on isolated cores under PREEMPT\_RT with one clock process, exactly as the station does. Beckhoff's own practice for several masters is the same shape: one master in master mode owns the time, the others run in slave mode and track it ([Beckhoff InfoSys](https://infosys.beckhoff.com/content/1033/fc1028/12113099659.html)). The per-limb design stays legitimate for two cases: fault isolation that goes beyond the cable (a limb controller that keeps a safe hold when the body computer is gone), and a fixture that is itself a limb with its own small computer - which is why the core must run at N = 1 too.

**When there are two or more computers, synchronization runs in three layers.** (1) Inside each network, EtherCAT distributed clocks keep the slaves within a microsecond of that network's reference slave. (2) Each bus process pins its network's reference to the host clock, so all networks on one computer share one tick. (3) Between computers, IEEE 1588 / 802.1AS gPTP over the switch disciplines the hosts' clocks to one grandmaster (the Thor, which JetPack 7 supports natively with PTP and NVIDIA Time Sync); a hardware-timestamping NIC and a PTP-aware switch keep this under a microsecond, a software-only PTP under about 50 us, both far inside a 1 ms cycle. The 5 Gbps switch therefore needs 802.1AS support and, if the control traffic shares it with sensors, either a VLAN with 802.1p priority for the setpoint and PDO-image traffic or a TSN schedule (802.1Qbv). Setpoints and PDO images between the Thor and the I/O computer travel as one UDP datagram per direction per cycle, about 2 kB each way at 1 kHz: 30 Mbit/s on a 5 Gbps link, with a switch hop of 5-20 us. The cycle budget then reads: tick, I/O computer exchanges six frames in parallel (0.2 ms), publishes the images (0.05 ms), Thor consumes and computes (0.3 ms), setpoints return (0.05 ms), written on the next tick. A whole-body loop at 1 kHz has margin; one at 2 kHz would be tight.

What a per-limb controller would add if chosen anyway: the same core with N = 1, a PTP client, and a local safe-hold behavior; no new protocol. The AxonDrive core design should keep that door open by making the clock process able to run as a PTP slave rather than only from a timer.

**Why not USB network adapters on Thor.** The Thor developer kit's USB-C ports are USB 3.2 Gen 1 at 5 Gbps and its USB-A ports 10 Gbps; neither carries PCIe, so a USB-C hub with six Ethernet adapters is six devices behind one host controller. Bandwidth is not the problem (an EtherCAT network at 1 kHz uses about 12 Mbit/s of 100BASE-TX), timing is: USB devices are polled in 125 µs microframes, share the controller's interrupt and DMA path, and carry no hardware timestamp, so the master cannot place its frame on the wire at a known instant or lock to the slaves' distributed clocks. On Linux, USB NICs show 100-300 µs of jitter with millisecond outliers at hub arbitration, which fails the 1 kHz budget outright. SOEM, Atlas and ethercrab all assume a raw PCIe port. The one PCIe path on the dev kit is the M.2 Key M slot that holds the SSD; a riser and a quad-port Intel card there gives four raw ports at the cost of the drive, which is why the six networks belong on the I/O computer rather than on Thor.

### Six networks on one Thor

The reason for six networks is modularity, not bandwidth: a limb, the head or the torso is a field-replaceable unit with its own short EtherCAT segment, so discovery, distributed clocks and diagnostics stay inside the unit, and a failed splitter takes out one segment rather than a long chain. The cost is six masters to run and synchronize. If the six masters are to live on Thor rather than on a separate I/O computer, there are three ways to get six ports onto it, in order of preference.

| Option | What it is | Thor side | Software | Verdict |
| --- | --- | --- | --- | --- |
| 1. Carrier with a PCIe slot and a six-port NIC | An industrial Thor carrier that exposes a PCIe slot (Auvidea X242 rev 3: Gen5 x8 slot, two 10 GbE, M.2 Gen5 x2, 24-48 V) with a single six-port Intel i350 card (Silicom PE2G6I35 class, x8) | Six raw PCIe MACs, each with its own queue and interrupt | The same compiled core and bus processes as the station, no special code | Preferred for the robot: identical software on bench and robot; the only cost is a carrier and a low-profile card in the torso |
| 2. Beckhoff CU2508 port multiplier | A 24 V box: one 1 GbE uplink, eight 100BASE-TX EtherCAT ports; the master prefixes each frame with a port tag, the box sends it time-controlled with microsecond precision and timestamps the returns; the eight strands' distributed clocks are synchronized | One raw 1 GbE MAC (the RJ45 negotiates to 1 GbE); Thor talks to the sensor switch over a carrier 10 GbE or the QSFP breakout | TwinCAT supports it natively; SOEM or Atlas would need the CU2508 prefix implemented in the core (bounded, two to three weeks, but Beckhoff-proprietary) | Purpose-built for exactly this, and the most compact; the dependency on Beckhoff's framing is the price |
| 3. VLAN trunk through a managed switch | Thor's 5 GbE RJ45 into a dedicated managed switch; six 1 GbE ports, one access VLAN each; the six bus processes send 802.1Q-tagged raw frames on the one port and the switch strips and re-adds the tags | One MAC shared by six masters: multi-queue, interrupt pinned to the clock core | SOEM and Atlas send tagged frames today; EtherCAT permits a switch between master and segment | Works on the developer kit now and is the bench path; store-and-forward adds about 15 µs per frame and the switch must carry nothing but the six VLANs; measure before trusting at 1 kHz |

![option 1 · carrier with a PCIe slot and a six-port NIC](images/option1.png)

Option 1 keeps every port a raw PCIe MAC, so the bus processes on Thor are the ones from the station.

![option 2 · Beckhoff CU2508 port multiplier](images/option2.png)

Option 2 moves the fan-out and the time-controlled transmit into Beckhoff's box; Thor needs one 1 GbE port and the core needs the CU2508 prefix.

![option 3 · managed switch, one access VLAN per segment](images/option3.png)

Option 3 needs no new hardware beyond the switch and runs on the developer kit today; the switch must carry nothing but the six VLANs.

USB adapters are excluded for the timing reasons above. Synchronization across the six segments is the same in all three options and is simpler than the two-host case: the clock process on Thor ticks all six bus processes from one host clock, each segment's reference slave is disciplined to that tick, and the per-segment SYNC0 offset is measured once and compensated, so the segments act as one 1 kHz network without gPTP between them. gPTP remains only on the sensor and camera switch. The I/O-computer arrangement of the Requirements section stays the fallback if the carrier route is not taken.

## Cameras and depth sensors

Six cameras (head stereo pair, torso, both wrists, both ankles) and four RealSense units (front, back, both shoulders) for collision avoidance. The rule that keeps the control network deterministic: **raw camera streams never touch the control switch.** The six cameras go to the Thor over GMSL 2/3 through a carrier's deserializers (6 Gbps per link, hardware-timestamped), or over the Holoscan Sensor Bridge on the QSFP; stereo depth for the head pair and any wrist pair is computed on the Thor's GPU, where three 1080p30 pairs are a small fraction of its capacity. The RealSense D555 PoE computes depth on the camera (Vision SoC V5), streams up to 1280x720 at 90 fps depth and 1280x800 at 60 fps RGB over Gigabit Ethernet, is powered by PoE+ at 30 W class with about 5.5 W typical draw, carries an IMU, and is IP65; RealSense suggests a 2.5, 5 or 10 GbE switch when several share one link, and lists no PTP, only hardware sync through USB ([RealSense D555 PoE](https://realsenseai.com/products/d555-poe/)).

| Sensor set | Count | Link | Bandwidth each | Where it lands |
| --- | --- | --- | --- | --- |
| Cameras: head stereo, torso, wrists, ankles | 6 | GMSL 2/3 or HSB to the Thor | 1.5-3 Gbps raw at 1080p60 | Thor ISP and GPU; never the switch |
| RealSense D555 PoE: front, back, shoulders | 4 | GigE PoE+ into a PoE switch | 0.3-1 Gbps depending on depth and RGB modes | A sensor VLAN on the 5 Gbps switch, or its own 10 GbE PoE switch into a Thor 25GbE port |
| Livox Mid-360 lidar | 1 | 100 Mbit/s Ethernet, UDP | about 30 Mbit/s point cloud, 200 Hz IMU | Sensor VLAN |
| Control: PDO images and setpoints | 6 networks | 5 Gbps switch, control VLAN with priority | about 30 Mbit/s total at 1 kHz | Thor and the I/O computer |

Four D555 units at full rate approach 4 Gbps and would saturate a 5 Gbps switch shared with control; at the modes collision avoidance needs (720p at 30 fps depth, RGB off or at low rate) they use under 1.5 Gbps together. Decide the modes first, then the switch: a 10 GbE PoE+ switch for sensors and the 5 Gbps switch for control is the clean layout; one switch with VLANs and priority is acceptable if sensor modes are capped. Time stamps: GMSL cameras and the Thor share one clock; D555 frames carry camera time without PTP, so align them by the hardware sync input or by a latency measurement at setup, as the IMU tap test does.

## Requirements

**Development and test station** - the computer that runs the Python application, the compiled core with six bus processes, the simulated plant, and the self-test suites against limb fixtures. Sized for whole body so the same station serves every stage.

| Item | Requirement | Why |
| --- | --- | --- |
| CPU | x86-64, 16+ cores, with at least 8 performance cores at 5 GHz class single-thread | Tk and the analysis are single-threaded; 7 isolated cores (6 buses + clock) plus the GUI, the physics process and parallel pytest |
| Core isolation | `isolcpus` / `nohz_full` for 7 cores, SCHED\_FIFO, NIC IRQs pinned, performance governor | 1 kHz with tens of microseconds of jitter |
| OS | Ubuntu 24.04 with the PREEMPT\_RT kernel (in-tree since 6.12; Ubuntu's real-time kernel) | The core's cadence; matches JetPack 7's kernel line |
| Memory | 64 GB (128 GB for whole-body analysis) | Two-minute rings for 40 actuators and 20 IMUs, logs opened in polars, MuJoCo |
| Storage | 2-4 TB NVMe, a second NVMe for logs | 50 GB per whole-body hour in binary; a shift is a terabyte |
| EtherCAT ports | 6 raw Ethernet ports: two quad-port Intel i350/i225 cards, or six i210 | One MAC per network; no shared ports, no USB NICs |
| Uplink | 1x 5 GbE or 10 GbE with hardware PTP timestamping | PTP grandmaster for the bench, the robot's switch, log transfer |
| GPU | Discrete RTX class, 16-24 GB | Offline analysis and learning over 50 GB sessions, MuJoCo rendering, stereo development; optional for the torso stage |
| Form | Desktop or short-depth rack, not a laptop | The measured 0.3-0.5 s stalls shrink about 10x; a laptop cannot hold six NICs |
| Software | Python 3.12, numpy, polars, MuJoCo; the core in C or Rust; SOEM or Atlas; a Jetson Thor developer kit as a hardware-in-the-loop target | The tool chain the plan assumes |

**Onboard runtime** - two boxes and one switch.

| Item | Requirement | Why |
| --- | --- | --- |
| Perception and planning | Jetson AGX Thor (T5000) with JetPack 7, PREEMPT\_RT, PTP grandmaster | 2,070 FP4 TFLOPS, 128 GB; GMSL/HSB cameras; also hosts the 1 kHz whole-body loop on isolated cores |
| Real-time I/O | Industrial x86 with 6 Intel NICs plus one 5 GbE PTP port, PREEMPT\_RT, fanless, 15-40 W (or a Thor on a custom carrier with a PCIe switch and NICs, at the cost of a carrier design) | Six EtherCAT masters, one clock, PDO images to shared memory and over the switch |
| Switch | 5 Gbps (or 10 GbE) managed, 802.1AS gPTP, VLANs with 802.1p priority; PoE+ on the sensor side or a second PoE switch | Control VLAN for setpoints and images; sensor VLAN for RealSense and lidar |
| Cameras | 6 GMSL 2/3 cameras on a deserializer carrier or HSB | Hardware-timestamped on the Thor's clock, no switch load |
| Depth sensors | 4 RealSense D555 PoE, modes capped for collision avoidance | Depth computed on the camera, under 1.5 Gbps together |
| Logging | 1 TB NVMe on the Thor plus 1 TB on the I/O computer; sessions pulled to the station over the switch | 15 MB/s telemetry plus sensor streams |
| Safety | Hardware E-stop chain independent of both computers; the I/O computer holds position on loss of the Thor; drives hold on loss of the I/O computer (deadman) | Three layers, none of them Python |
| Power | Thor 40-130 W, I/O 15-40 W, switch 10-20 W, cameras and sensors 30-40 W | About 200 W of compute and sensing at the top end |

## Accelerating the Python side

The fastest Python is the Python that is not on the real-time path. After the split, what remains in Python is the GUI, the test engine, the analysis and the repeatability tool, and each has a known lever:

1. **Compile the cadence, not the application.** The bus cycle, the setpoint generators, the simulated plant, the ring and the recorder move to the core (C or Rust). That removes every stall measured so far and the 385 Hz cadence; nothing else on this list matters until it is done.
2. **Vectorize the analysis.** The repeatability resampling, the step-response fits, the track math and the mount fits are per-sample Python loops today; as numpy over whole columns they run 50-100x faster, and polars reads a 50 GB session in seconds from Parquet where CSV takes minutes. This is a few days of work and applies to every stage.
3. **Binary logs.** The recorder's CSV formatting was 90,000 string operations per second for three motors; at whole body it would be 1.5 million. Parquet or the existing ULog writer, written by the core, and the Python side only reads.
4. **A worker process for the GUI's heavy pages.** The 3-D track, the Analyze page and the repeatability plots render in a child process (`multiprocessing`, or a second interpreter under Python 3.12's per-interpreter GIL) and hand the GUI finished images; the Tk thread then never holds the interpreter for more than a few milliseconds.
5. **The GPU for learning only.** cupy or torch for the tuning agent's models and for batch analysis over many sessions; never for the live path, where the transfer latency exceeds the compute saved.
6. **Leave Tk alone.** The GUI is the part that works, and its users are the test engineers; a rewrite in a web framework is a year of risk for no measurement gain.

Faster hardware (A4) is the lever with the least engineering: the measured stalls scale with single-thread speed, so a 5 GHz class desktop takes the present code under its thresholds while the split is built.

## Design decisions

**Bus count is a configuration, not the architecture.** A single bus carries whole body: a 40-slave frame is about 6 kB, 50 Mbit/s at 1 kHz on a 100 Mbit/s line, about 0.6 ms of frame plus propagation per cycle - which is what Artemis runs today at 400 Hz on one bus. The case for six buses is fault isolation (a cable fault takes out a limb, not the body), cycle latency (a short ring returns in a tenth of the time) and bench topology (one bus per fixture). So the core runs N = 1 to match the robot and N = 6 for fixtures; if it only works as six, the robot configuration is the one that cannot be tested.

**One clock owns the cycle.** Six masters are six distributed-clock domains with no relation to each other; for characterization that is tolerable (host timestamps, aligned afterward), for anything called whole-body control every joint's sample must belong to the same tick. One clock process (timerfd or a hardware timer) and bus processes that wait on it (a futex or sequence counter in shared memory), send their frames at the tick, and pin their bus's DC reference to the host clock. This also removes the lost-cycle problem by construction.

**Simulate at the slave level.** Per-motor mass-spring-dampers inside the master cannot show joint interaction. One multibody physics process (MuJoCo runs a 40-DOF humanoid well above 1 kHz on one core, with contacts) presents itself to the bus processes as the slaves would: through shared memory PDO images for pure simulation, or as real EtherCAT slaves (SOES on a PC with an ESC, or slave eval boards) for hardware-in-the-loop, where a real limb and a simulated limb share a bus and nothing above the PDO image knows which world it is in.

**Ordinary Ethernet stays outside the real-time loop.** Shared memory on one machine is the deterministic path. 1-10 GbE is for the GUI, logging to another box, the fleet, offline analysis and a physics box elsewhere; whole-body telemetry is about 120 Mbit/s, so 1 GbE is plenty until cameras. Cross-machine hardware-in-the-loop uses raw UDP on a dedicated link with a 1 ms budget (sub-100 us on a quiet segment), treated as a measured latency, not as sync; tighter than that, put the simulated limb on the bus as a slave.

**Master and language.** Each bus process can wrap SOEM (what AxonDrive wraps now) or Atlas, Apptronik's C master; building on Atlas means the benches run the robot's own master and the data means the same thing on both. For the core itself, C is the zero-learning-curve choice (SOEM and the Axon firmware are C); Rust buys compiler-checked sharing across forty rings and a dozen threads, `ethercrab` as a pure-Rust master, and crates for serial and IPC, at a few weeks of fluency. Rust if the core will live for years and others will touch it; C if it must exist in a month. Either way the GUI stays Python.

**Real-time Linux is a requirement at stage 1, not an option:** PREEMPT\_RT kernel, SCHED\_FIFO on isolated cores with NIC interrupts pinned alongside, performance governor, quad-port i210/i350 cards for six ports - and root.

## Recommendations and plan

**Short term (weeks): get clean, repeatable `--sim` runs on the present code and read the thread dumps.** Trim the GUI during a test, confirm the cause of the bus-thread stalls, and establish a repeatability baseline the split can be measured against. **Long term (quarters): the split, built for the tree from the start,** so a joint, a limb and the body are configuration, not rewrites; a multibody physics process behind the PDO image; Atlas as the master in each bus process; real-time Linux on a desktop-class station. The GUI, tests and analysis stay Python throughout.

| # | Step | Scope | Estimate | Done when |
| --- | --- | --- | --- | --- |
| 1 | Check in 0.8.101; three `--sim` runs with the Monitor open; send a status log with a *GUI stalled* line | Read *the other threads stood at* to learn whether the bus threads wait on a lock or on the interpreter | 1 day | Cause of the bus stall named |
| 2 | A1a: no 3-D redraw during a sine step, no Params badge refresh during a test, status strip 1 Hz, plots 5 Hz; A1b switch-interval experiment | GUI only; one drop | 2-3 days | Five consecutive sim runs PASS with no *host stood still* line and the bus rate at 400 Hz |
| 3 | Repeatability baseline: last 5 passed runs, tracks and signals, saved | The reference the split must beat | 1 day | Baseline table in `test_results/` |
| 4 | Core design note: process layout, shared-memory record formats, clock, IPC to the GUI, binary log format, tree description | Decide C vs Rust, SOEM vs Atlas | 1 week | Reviewed with the Atlas owners |
| 5 | Core, stage 1: one clock process, N bus processes (N = 1..6, SOEM or Atlas), simulated slaves behind the PDO image, history ring, binary recorder, setpoint generators (sine, ramp, sweep, coupled mirror) | `--sim` only at first; the existing tests run against the core | 3-4 weeks | Current test suite passes against the core; repeatability better than the baseline; 1 kHz held on an isolated core |
| 6 | GUI as a client: Monitor, Move and Test pages read shared memory at 50-100 Hz; deadman moves into the core | Python side; remove `master.py`'s cycle thread and the runner's inner loops | 2 weeks | All pages work against the core in `--sim` |
| 7 | Real rig on the core: Atlas or SOEM in the bus process, PREEMPT\_RT, SCHED\_FIFO, pinned NIC IRQs | Torso fixture, then one joint | 2 weeks | The torso test passes on the rig from the core; jitter measured |
| 8 | Kinematic tree and per-joint views: joints, links, sensor mounts from configuration; every IMU drawn where the model puts it; residuals | First multi-IMU joint | 3 weeks | A 3-5 actuator joint with 2-3 IMUs characterized end to end |
| 9 | Physics process: MuJoCo (or Pinocchio) behind the PDO image; joint interaction in `--sim`; hardware-in-the-loop option via slave boards | Limb stage | 4 weeks | A simulated limb runs the same tests as a real one |
| 10 | Tuning agent: headless run, metrics from repeatability, parameters on a git branch, Claude decision step, human gate on the rig | Builds on 3 and 5 | 2 weeks | One parameter (IMU mount, then pair moment arm, then PD gains) tuned automatically in `--sim` |

Steps 1-3 are the short term (about one week). Steps 4-7 are the split (about two months of focused work). Steps 8-10 take the result to joints and limbs (about two more months); whole body is then configuration plus the physics process on a stronger station. Estimates assume one developer and the test suite as the acceptance gate for every step.

## Appendix A: a commercial development and test station

The station runs the Python application and the compiled core with one bus process per EtherCAT network, the simulated plant and the self-test suites against fixtures, and later serves as the PTP grandmaster for a bench robot. The requirements below restate the Requirements section as numbered, testable items; *must* items decide whether a machine can do the job at all, *should* items decide how long it stays adequate.

| # | Requirement | Level | Value | Why |
| --- | --- | --- | --- | --- |
| R1 | Single-thread speed | must | Top-tier desktop core, 5 GHz class boost, current generation | Tk, the test engine and most analysis are single-threaded; the measured GUI stalls scale with this number |
| R2 | Core count | must | 16 or more cores, at least 8 of them performance cores | 7 isolated cores (six buses plus the clock) with the GUI, physics and parallel pytest on the rest |
| R3 | Core isolation and real time | must | Ubuntu 24.04 with the real-time kernel; `isolcpus`, `nohz_full`, SCHED\_FIFO; no firmware SMI storms | 1 kHz with tens of microseconds of jitter; a consumer board with aggressive power management can fail this |
| R4 | Memory | must / should | 64 GB must, 128 GB should, expandable to 192 GB or more | Rings for 40 actuators and 20 IMUs, sessions opened in polars, MuJoCo |
| R5 | Storage | must | 2 TB NVMe Gen4 or Gen5 for the system plus a second 2-4 TB NVMe for logs; M.2 slots for both | 50 GB per whole-body hour; the log drive is written at 15 MB/s while the system drive is read |
| R6 | EtherCAT ports | must | Six raw Ethernet ports on PCIe NICs: two quad-port Intel i350 or i225/i226 cards, or three dual-port; each its own MAC, raw socket access | One port per network; USB or shared ports are excluded |
| R7 | PCIe slots | must | At least two free PCIe x4 (or x8) slots after the GPU, plus the slot the GPU takes | The two quad-port NICs; a third slot for a PTP-capable 10 GbE card |
| R8 | PTP uplink | should | One 5 or 10 GbE port with hardware timestamping (Intel X550/X710/E810 class, or the board's own i225/i226 at 2.5 GbE) | Grandmaster for the bench robot, log transfer to the station |
| R9 | GPU | should | Discrete RTX class with 16-24 GB; a PCIe x16 slot and the power for it | Offline analysis and learning over 50 GB sessions, MuJoCo rendering, stereo development; not needed for the torso stage |
| R10 | Form and cooling | must | Desktop tower or 4U short-depth rack, sustained all-core load without throttling; not a laptop | A laptop cannot hold six NICs and throttles |
| R11 | Expansion | should | Room for a second GPU or a capture card, 1000 W class power supply | Stereo camera development, a second Thor as a target |
| R12 | Support | should | Linux-certified, vendor firmware with power-management controls, 3-year on-site | The real-time kernel and isolated cores depend on firmware behaving |

### A.1 Candidate computers

Five commercially available machines were checked against the table above, from the vendors' own specification pages (November 2026). Two are Linux-native System76 towers; three are the Threadripper PRO workstations of Dell, HP and Lenovo, which are the only desktop-class machines with enough PCIe slots for two quad-port NICs, a PTP card and a GPU at once. Prices are configure-to-order; only Dell publishes a base price on the page.

| Candidate | CPU (as configured for AxonDrive) | Memory | PCIe slots | M.2 | Onboard Ethernet | PSU | Linux | Source |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| System76 Thelio Major r5-n4 | Threadripper 9960X (24 cores, 5.4 GHz) or 9970X/9980X; TR PRO 7955WX also offered | up to 512 GB DDR5-5600, 4 DIMMs, no ECC | 2x PCIe 5.0 x16, 1x PCIe 4.0 x16 | 3x Gen5 + 1x Gen4 | 10 GbE Marvell AQC113C + 2.5 GbE Realtek RTL8125 | 1000 W or 2x 750 W SFX | Pop!\_OS or Ubuntu preinstalled, open firmware | [System76 tech docs](https://system76.com/tech-docs/models/thelio-major-r5-n4/specs) |
| System76 Thelio Mira r5-n4 | Ryzen 9 9950X (16 cores, 5.7 GHz) | up to 192 GB DDR5 (128 GB and above run at 3600 MT/s) | 1x PCIe 5.0 x16, 2x PCIe 4.0 x1 (x16 physical) | 1x Gen5 + 2x Gen4 (shared) | 2.5 GbE Realtek RTL8125BG | 750 W or 1000 W SFX | Pop!\_OS or Ubuntu preinstalled | [System76 tech docs](https://system76.com/tech-docs/models/thelio-mira-r5-n4/specs) |
| Dell Precision 7875 Tower | Threadripper PRO 9955WX (16 cores, 4.5-5.4 GHz) or 7955WX; up to 96 cores | up to 2 TB DDR5-5600 ECC RDIMM, 8 channels | 6 slots: Gen5 x16, Gen4 x16, 2x Gen4 x8, Gen5 x8, Gen4 x8 (x4 electrical) | 4 (2 internal, 2 front flexbay) | 1 GbE + 10 GbE | 1000 W or 1350 W | Ubuntu 24.04 LTS factory option | [Dell product page](https://www.dell.com/en-us/work/shop/cty/pdp/spd/precision-t7875-workstation), base $4,958 with 12-core CPU |
| HP Z6 G5 A | Threadripper PRO 7955WX (16 cores, 5.3 GHz); up to 96 cores | up to 1 TB DDR5-5600 ECC, 8 DIMMs | 6 slots: PCIe 5.0 x16 and x4, PCIe 4.0 x16 and x4 (review table and text disagree on the split) | 2 onboard, 4 more via 5.25 in bay | 1 GbE Realtek only | 775 W, 1125 W or 1450 W | Ubuntu 22.04 LTS, RHEL certified | [StorageReview](https://www.storagereview.com/review/hp-z6-g5-a-workstation-review) |
| Lenovo ThinkStation P8 | Threadripper PRO 9955WX (16 cores, 5.4 GHz) or 7955WX; up to 96 cores | up to 1 TB DDR5 ECC RDIMM, 8 DIMMs, up to 6400 MT/s | 7 slots: 4x PCIe 5.0 x16, 2x PCIe 5.0 x8, 1x PCIe 4.0 x8 | 3x Gen5 onboard + 1 front flex tray | 10 GbE Aquantia AQC113 + 1 GbE Realtek RTL8111EPP | 1000 W or 1400 W Platinum | Ubuntu 22.04 or 24.04 LTS preload, RHEL 9 certified | [ThinkStation specs](https://thinkstation-specs.com/thinkstation/p8/) |

All five are Zen 4 or Zen 5 AMD machines; Intel's current desktop line has no equivalent with eight memory channels and seven slots, and a Xeon W tower costs more for the same single-thread speed. The Intel NICs the requirements name are add-in cards in every case: Intel i350-T4 (PCIe 2.1 x4, four 1 GbE ports) or I226-based quad cards for the buses, and an Intel X710-T2L or E810 for the PTP uplink.

### A.2 Candidates against the requirements

A row per requirement. **Yes** means the machine meets it as configured; **partial** names the gap; **no** means it cannot be configured to meet it.

| # | Requirement | Thelio Major | Thelio Mira | Precision 7875 | Z6 G5 A | ThinkStation P8 |
| --- | --- | --- | --- | --- | --- | --- |
| R1 | Single-thread speed | yes, 5.4 GHz | yes, 5.7 GHz, the fastest of the five | yes, 5.4 GHz with 9955WX | yes, 5.3 GHz | yes, 5.4 GHz with 9955WX |
| R2 | 16+ cores, 8+ performance | yes, 24 | yes, 16 | yes, 16 to 96 | yes, 16 to 96 | yes, 16 to 96 |
| R3 | Core isolation, real time | yes; open firmware, power management controllable | partial: consumer board, SMI behaviour under load must be measured | yes; enterprise BIOS with C-state and SMI controls | yes; same | yes; same |
| R4 | 64 GB must, 128 GB should | yes, 512 GB, no ECC | partial: 128 GB only at 3600 MT/s | yes, 2 TB ECC | yes, 1 TB ECC | yes, 1 TB ECC |
| R5 | 2 TB + 2-4 TB NVMe | yes, 4 M.2 | yes, 3 M.2 (two share lanes) | yes, 4 M.2 | yes, 2 + 4 M.2 | yes, 4 M.2 |
| R6 | Six raw ports on PCIe NICs | yes, two quad cards | partial: quad cards fit the x1 slots and EtherCAT needs no bandwidth, but both x1 slots are then used | yes | yes | yes |
| R7 | Two free x4/x8 slots after the GPU | partial: two left, no third for a PTP card | no: only x1 slots after the GPU | yes, five left | yes, five left | yes, six left |
| R8 | PTP uplink with hardware timestamps | partial: onboard AQC113, verify timestamping in the atlantic driver, else no slot for an X710 | no: Realtek 2.5 GbE, no free slot | yes, add X710-T2L | yes, add X710-T2L | yes, add X710-T2L, or verify the onboard AQC113 |
| R9 | RTX GPU 16-24 GB | yes | yes, one GPU | yes | yes | yes |
| R10 | Tower, sustained load | yes | yes | yes | yes | yes |
| R11 | Second GPU, 1000 W | partial: a second GPU takes the NIC slot | no | yes, 1350 W | yes, 1450 W | yes, 1400 W |
| R12 | Linux-certified, 3-year on-site | partial: Linux native, 1-year standard warranty | partial: same | yes, Ubuntu 24.04 factory, ProSupport | yes, Ubuntu and RHEL, 3-year | yes, Ubuntu 24.04 preload, 3-year |

**Recommendation.** The Lenovo ThinkStation P8 and the Dell Precision 7875 are the two machines that meet every must and every should, and they are near-identical for this job: the P8 has one more slot and faster memory, the 7875 publishes its price and a factory Ubuntu 24.04 image. Either should be configured with the Threadripper PRO 9955WX (16 cores at 5.4 GHz is the right balance of single-thread speed and cores; more cores buy nothing for this workload), 128 GB ECC in eight 16 GB DIMMs for full memory bandwidth, an RTX 4500 Ada or 5000 Ada, a 2 TB Gen5 system drive and a 4 TB log drive, Ubuntu 24.04, and three add-in cards: two Intel i350-T4 (or I226 quad) NICs and one Intel X710-T2L. Configured that way, the vendors' online prices put either at roughly US$9,000 to 12,000 before the NICs (about $900 for the three cards); that is an estimate from the configurators, not a quote.

The Thelio Major is the choice if open firmware and a Linux-first vendor matter more than slot count: it holds the GPU and both quad NICs, but then has no slot for a PTP card and only a one-year warranty. The Thelio Mira is a fast, inexpensive developer box for the single-bus and simulation stages (its 9950X has the best single-thread speed of the five) but cannot become the six-network station: after the GPU it has two x1 slots and a Realtek NIC, so it fails R7, R8 and R11 structurally.

## Appendix B: the onboard runtime computer

The onboard runtime is two roles, which may be one box or two: the **brain** that runs perception, the whole-body controller and any learned policy, and the **real-time I/O** that owns the EtherCAT networks and the 1 kHz loop. The requirements below are stated per role so a candidate can be scored on the role it is offered for; a vendor-integrated unit that claims both is scored on both.

### B.1 Onboard requirements

| # | Requirement | Role | Level | Value | Why |
| --- | --- | --- | --- | --- | --- |
| E1 | Real-time loop cores | I/O | must | 8 or more cores with at least 3 isolable for the clock and bus processes; x86 or Arm | One bus process per network today, six later, plus the clock, without sharing a core with Linux |
| E2 | Real-time OS | both | must | Linux with PREEMPT\_RT, cyclictest under 50 µs max latency at 1 kHz over 24 h | The 1 kHz target with tens of microseconds of jitter |
| E3 | EtherCAT ports | I/O | must | Raw Ethernet on PCIe (or on-SoC MAC with a raw-socket driver): 1 port now, 6 later, no USB adapters | DC synchronisation needs deterministic transmit timing; USB NICs are polled and untimestamped (see Six networks) |
| E4 | Inter-host link | both | must | 5 GbE or faster with IEEE 802.1AS hardware timestamping, able to act as grandmaster | Brain to I/O computer state exchange at 1 kHz, and one time base across hosts |
| E5 | Camera input | brain | must | 6 GMSL2/3 cameras to the brain's ISP; a separate sensor network for 4 PoE RealSense and the Livox lidar | Head, torso, two wrists, two ankles; depth and lidar never on the control switch |
| E6 | Perception and policy compute | brain | must / should | 200 INT8 TOPS must (today's stereo and detection); 1,000+ FP8/FP4 TFLOPS should (vision-language-action policies) | Stereo depth from six cameras at 30 Hz with a detector, and headroom for learned control |
| E7 | Memory | both | must | 64 GB brain, 128 GB preferred; 16 GB I/O | Camera pipelines, models and the rings; the I/O box holds only the PDO image and its logs |
| E8 | Storage | both | must | NVMe, 1 TB brain, 256 GB I/O; 50 GB per whole-body hour of logs | Session recording at 15 MB/s without touching the loop |
| E9 | Power and thermal | both | must | 9-36 V DC input; brain 60-130 W, I/O under 60 W; -10 to 55 °C; fanless or ducted, no throttling at sustained load | Battery bus, enclosed torso |
| E10 | Size and ruggedness | both | should | Under 3 kg per unit, shock and vibration rated, IP20 or better inside the torso | Mounted in a moving humanoid |
| E11 | Longevity | both | should | 5 to 10 years of supply, long-term support OS | The platform outlives the project |
| E12 | Software | both | must | CUDA or an equivalent runtime and ROS 2 on the brain; an EtherCAT master stack (SOEM, Atlas, ethercrab, TwinCAT or CODESYS) with DC on the I/O | The compiled core and the Python tooling have to run unchanged |

### B.2 Candidates

Brain candidates are the NVIDIA Jetson modules and the Qualcomm robotics SoC, bare or in a vendor box; I/O candidates are the industrial fanless PCs that already serve as EtherCAT masters in automation. One unit, the Advantech MIC-742-AT, is offered for both roles.

| Candidate | Role offered | Compute | Memory | Ethernet | Expansion | Power, temperature | Software | Source |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NVIDIA Jetson AGX Thor Developer Kit (T5000) | brain | 14-core Neoverse V3AE, 2560-core Blackwell GPU, 2,070 FP4 TFLOPS | 128 GB LPDDR5X, 273 GB/s | 1x 5 GbE RJ45, QSFP28 with 4x 25 GbE; USB-C is 5 Gbps (not PCIe) | 1x M.2 Key M (holds the 1 TB SSD) | 9-28 V DC, 40-130 W; dev kit is not temperature rated | JetPack 7, Ubuntu 24.04, kernel 6.8 with PREEMPT\_RT, PTP | [NVIDIA](https://docs.nvidia.com/jetson/agx-thor-devkit/user-guide/latest/hardware_layout.html), $3,499 |
| Advantech MIC-742-AT (Thor T5000) | brain + I/O | Same T5000 module | 128 GB | 1x 5 GbE RJ45, QSFP28 4x 25 GbE | M.2 2280 NVMe x4, M.2 E-key x1, M.2 B-key; 8x GMSL2 via FAKRA; 4x CAN FD | 19-36 V DC, -10 to 60 °C with airflow, 3 kg | JetPack 7.0; Advantech ships CODESYS EtherCAT motion with a real-time kernel on this unit | [Mouser](https://www.mouser.co.uk/new/advantech/advantech-mic-742-at-ai-inference-systems), [Advantech news](https://www.advantech.com/emt/resources/news/advantech-integrates-nvidia-jetson-powered-computing-with-codesys-ethercat-motion-control-for-physical-ai) |
| NVIDIA Jetson AGX Orin 64 GB | brain | 12-core Cortex-A78AE 2.2 GHz, 2048-core Ampere GPU, 275 INT8 TOPS | 64 GB LPDDR5, 204.8 GB/s | up to 10 GbE on the dev kit | PCIe x16 (x8 Gen4), M.2 Key M x4, M.2 Key E; 16-lane CSI, 6 cameras | 15-60 W | JetPack 6, Ubuntu 22.04 | [NVIDIA](https://www.nvidia.com/en-us/autonomous-machines/embedded-systems/jetson-orin/), [dev kit $1,999](https://www.hackster.io/news/nvidia-launches-275-tops-jetson-agx-orin-developer-s-kit-at-1-999-bbb5ff80e050), module $1,599 |
| Advantech AIR-030 (AGX Orin 64 GB) | brain | Same AGX Orin 64 GB, 275 TOPS | 64 GB | 3x 2.5 GbE Intel i225, 2 with PoE option | optional PCIe x16 (x8) riser, M.2 B-key, 2x CAN, 2x MIPI CSI | 9-36 V DC, -10 to 55 °C at 50 W, 3.6 kg | JetPack 6.2, Ubuntu 22.04 | [Advantech datasheet](https://advdownload.advantech.com/productfile/PIS/AIR-030/file/AIR-03020260330175926.pdf) |
| Qualcomm Dragonwing IQ-9075 EVK | brain | Qualcomm CPU cores, Adreno GPU, 100 dense TOPS NPU | 36 GB LPDDR5 with link ECC | 1x 2.5 GbE | PCIe x4 Gen4 slot (switched), M.2 E-key; 4x MIPI CSI, 16 camera inputs supported | 20 V DC; 10-year longevity | Ubuntu and upstream Linux, Yocto; real time not stated | [Qualcomm EVK brief](https://www.qualcomm.com/content/dam/qcomm-martech/dm-assets/documents/Qualcomm-Dragonwing-IQ-9075-EVK-Product-Brief.pdf), [product page](https://www.qualcomm.com/products/internet-of-things/robotics-processors/iq9-series/iq-9075) |
| Neousys Nuvo-11000 (Core Ultra 200S) | I/O | Intel Core Ultra 200S desktop, up to 24 cores, 36 TOPS NPU | up to 96 GB DDR5-6400 | 6x 2.5 GbE with PoE+, optional 10 GbE | up to 2x PCIe x16 Gen4 in the Cassette; MezIO DIO and serial | 8-48 V DC, -25 to 70 °C fanless | Linux; SOEM, Atlas or ethercrab on the six i226-class ports | [Neousys](https://www.neousys-tech.com/en/news/press-room/2025/463-neousys-technology-unveils-nuvo-11000-series-rugged-fanless-computers-boosting-ai-enabled-computing-performance) |
| Beckhoff C6030-0080 | I/O | Core i7-11850HE, 8 cores, 2.6 GHz base | up to 64 GB DDR4 | 3x 2.5 GbE + 1x 1 GbE onboard | 2x M.2 (NVMe up to 1.28 TB), no PCIe slot | 24 V DC, 0-55 °C (70 °C option), 76 x 132 x 133 mm | TwinCAT 3 (platform 80), TwinCAT/BSD or Beckhoff RT Linux; EtherCAT master with DC built in | [Beckhoff](https://www.beckhoff.com/en-en/products/ipc/pcs/c60xx-ultra-compact-industrial-pcs/c6030-0080.html) |
| OnLogic Karbon 804 | I/O | Intel 12th-gen Alder Lake-S up to Core i9, 16 cores | up to 64 GB DDR4 ECC | onboard ports plus ModBay modules, up to 14 Ethernet ports | 1x dual-slot or 2x single-slot PCIe Gen4 x16, dual ModBay, up to 6x 2.5 in drives | -40 to 70 °C, fanless hybrid | Linux | [CNX Software](https://www.cnx-software.com/2022/01/14/onlogic-karbon-800-series-alder-lake-s-embedded-computers/) |

### B.3 Candidates against the requirements

Brain candidates first, then I/O candidates. Thor is the reference column in each table.

| # | Requirement (brain) | Jetson AGX Thor | MIC-742-AT (Thor) | AGX Orin 64 GB / AIR-030 | IQ-9075 EVK |
| --- | --- | --- | --- | --- | --- |
| E2 | PREEMPT\_RT, under 50 µs | yes, JetPack 7 ships the RT kernel; measure on the 14 cores | yes, same kernel; vendor-tuned for CODESYS | yes, JetPack 6 RT kernel; 12 slower cores | partial: Linux yes, real-time kernel not stated |
| E4 | 5 GbE+ with 802.1AS | yes, 5 GbE RJ45 and 4x 25 GbE, PTP supported | yes, same | partial: 10 GbE on the dev kit, 2.5 GbE i225 on AIR-030 (i225 supports PTP) | no: one 2.5 GbE port, timestamping not stated |
| E5 | 6 GMSL cameras | yes, via a GMSL carrier or HSB | yes, 8x GMSL2 built in | yes, 6 cameras on 16 CSI lanes; AIR-030 exposes 2 | partial: 4 CSI connectors |
| E6 | 200 TOPS must, 1,000+ FP4/FP8 should | yes, 2,070 FP4 TFLOPS | yes, same | partial: 275 INT8 TOPS, no FP4 | partial: 100 dense TOPS NPU |
| E7 | 64 GB, 128 preferred | yes, 128 GB | yes, 128 GB | partial: 64 GB | no: 36 GB |
| E8 | 1 TB NVMe | yes | yes, 1 TB fitted | yes, M.2 x4 | partial: 128 GB UFS plus the x4 slot |
| E9 | 9-36 V, 60-130 W, -10 to 55 °C | partial: dev kit is bench hardware; a rugged carrier is needed on the robot | yes, 19-36 V, -10 to 60 °C | AIR-030 yes; dev kit partial | partial: 20 V bench kit |
| E11 | 5-10 years | yes, Jetson module lifecycle | yes | yes, but one generation older | yes, 10-year stated |
| E12 | CUDA, ROS 2 | yes | yes, plus CODESYS EtherCAT | yes | partial: no CUDA; Qualcomm AI stack and ROS 2 |
| I/O role | Could it also own six networks? | no as shipped: one RJ45; a quad NIC on the M.2 slot gives four and costs the SSD | partial: Advantech runs EtherCAT on it with CODESYS, port count still one RJ45 plus QSFP breakouts | partial: PCIe x8 slot takes one quad NIC | partial: x4 slot takes one quad NIC |

| # | Requirement (I/O) | Jetson AGX Thor (reference) | Nuvo-11000 | Beckhoff C6030-0080 | OnLogic Karbon 804 |
| --- | --- | --- | --- | --- | --- |
| E1 | 8+ cores, 3 isolable | yes, 14 | yes, up to 24 | yes, 8 | yes, up to 16 |
| E2 | PREEMPT\_RT under 50 µs | yes | yes, standard x86 RT Linux | yes, TwinCAT RT or Beckhoff RT Linux, proven at sub-ms cycles | yes, x86 RT Linux |
| E3 | 6 raw ports, no USB | no, 1 | yes, 6 onboard plus PCIe for more | partial: 4 onboard, no slot; two C6030 would be needed | yes, PCIe x16 slots plus ModBay |
| E4 | 5 GbE+ with 802.1AS, grandmaster | yes | yes, optional 10 GbE; i226 ports timestamp | partial: 2.5 GbE ports, timestamping to verify | partial: through a ModBay or PCIe card |
| E7 | 16 GB | yes | yes | yes | yes |
| E9 | 9-36 V, under 60 W, -10 to 55 °C | partial | yes, 8-48 V, -25 to 70 °C fanless (a 24-core part exceeds 60 W; choose a 65 W-class SKU) | yes, 24 V, 0-55 °C, lowest power of the four | yes, -40 to 70 °C |
| E10 | Under 3 kg, rugged | partial | partial: 3-4 kg class | yes, under 2 kg | partial: 3-5 kg class |
| E11 | 5-10 years | yes | yes, industrial lifecycle | yes, Beckhoff lifecycle | yes |
| E12 | EtherCAT master with DC | partial: SOEM or Atlas must be ported and tuned | yes, SOEM/Atlas/ethercrab on Linux | yes, TwinCAT master out of the box; the Python tooling would talk ADS instead of shared memory | yes, SOEM/Atlas/ethercrab |

**Reading the tables.** For the brain, Thor is the only candidate that meets every must; Orin is adequate for today's perception but not for learned policies, and the Qualcomm part is a camera SoC rather than a whole-body controller. The MIC-742-AT is the Thor module in a robot-ready enclosure with GMSL and CAN already broken out, and it is the first commercial unit to ship EtherCAT motion on Thor; it is the strongest single-box option if Apptronik wants the brain and the single present network in one unit, at the cost of CODESYS rather than the compiled core.

For the I/O role, Thor is not a six-network master and should not be made into one. The Neousys Nuvo-11000 meets every I/O requirement out of the box: six Intel 2.5 GbE ports, an optional 10 GbE uplink, PCIe for growth, wide DC input and a fanless -25 to 70 °C rating. The Beckhoff C6030 is the smallest and the most proven EtherCAT master of the four, but it tops out at four ports and would pull the real-time core into TwinCAT. The Karbon 804 is a capable alternative to the Neousys unit with more storage and a wider temperature range, at more weight.

**Recommendation.** Brain: Jetson AGX Thor T5000, on the developer kit for the bench and on a rugged carrier (the MIC-742-AT or an equivalent GMSL carrier) for the robot. I/O: one Neousys Nuvo-11000-class fanless PC running the compiled core on real-time Linux, six Intel ports to the six networks, 10 GbE to Thor with gPTP. Together they are about 150 W and under 7 kg, inside the torso budget; the same two-box arrangement is what the development station emulates with its isolated cores, so the software moves between them without change.
