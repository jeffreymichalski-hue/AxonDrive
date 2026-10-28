# Distributed IMU Joint Architecture for Apollo — Design Vision and Comparison

Oct 27, 2026 · Jeff Michalski, Senior Robotics Systems Engineer · jeffreymichalski@apptronik.com

## Purpose and summary

The proposal: give every Axon joint an IMU and a time-synchronized limb sub-network, so each joint measures its own motion, each limb runs its own synchronized EtherCAT ring, and the whole body is assembled over a time-sensitive Ethernet backbone shared with perception. The verdict is that this is the right direction, with two conditions: the joint sub-networks must run Distributed Clocks (not implemented on Axon 6.2 today), and joint-level learning must be scoped to identification and compensation, with coordination kept at the whole-body level.

What the architecture changes, in one line each:

- **Proprioception** moves from inferred (encoders plus a model) to measured (every link's angular rate and gravity direction observed directly).

- **Balance** gains link-level inertial state and contact-impact detection at each foot and hand, instead of a single pelvis IMU extrapolated through the kinematic chain.

- **Network** changes from one bus with splitter boards to five or six limb sub-networks with a common clock, joined by a TSN Ethernet backbone with reserved bandwidth for motion and perception.

- **Computation** moves estimation to the joint (F28375D CLA and second core, or the F28P65x successor), limb-level fusion to a limb controller, and whole-body control and learning to the central computer.

- **Training** divides into per-joint identification (repeatable on the bench, flashed per unit), per-limb motion primitives, and a whole-body policy trained on a plant that behaves like its model.

The current Apollo 2 design has no joint IMUs, one pelvis IMU, one EtherCAT bus through splitter boards, free-run slaves without a common clock, and a central master (Synapse, now being replaced by Atlas). Apollo 3 moves the motor-controller network to switched 100BASE-T1 Ethernet, which makes the backbone question below the live one. The comparison is in the second-to-last section; the migration path, starting on the AxonDrive bench, is the last.

Assumptions stated once: joints stay on EtherCAT with Axon controllers; limb sub-networks tie together over switched Ethernet with time synchronization and QoS; perception shares that backbone. Figures for Apollo hardware are from the firmware and bench work to date, not from a system specification.

## What the IMUs add to proprioception and balance

A joint IMU turns three quantities that the robot today infers into quantities it measures: the link's angular velocity, the link's linear acceleration (which includes the gravity direction), and the timing of contact impacts. Each one closes a specific gap in the IMU-less design.

| Quantity                      | Without joint IMUs (today)                                                                                              | With joint IMUs                                                                                              | What it buys                                                                                                                               |
|-------------------------------|-------------------------------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------|
| Link angular velocity         | Differentiated encoder angle, summed down the chain from the pelvis IMU; noise and backlash accumulate link by link     | Measured at the link, 1 kHz or better, independent of the chain                                              | Velocity damping per link without differentiation noise; tracking of a flexing or backlashed joint                                         |
| Gravity direction at the link | Computed from pelvis attitude plus forward kinematics; wrong whenever a joint flexes, slips or has unmodeled compliance | Measured at the link from the accelerometer, filtered with the gyro                                          | Gravity feed-forward per joint from measurement, not from the model; the term AxonDrive carries as gravity_nm and gravity_zero_deg         |
| Link attitude                 | Only through the kinematic chain                                                                                        | Fused from gyro and accelerometer per link; chain gives a second estimate                                    | Kinematic consistency check: the chain and the IMU must agree, so a slipped encoder, a bent link or a loose mount is detected in one cycle |
| Contact and impact            | Seen at the pelvis after it has propagated through the legs; delayed and smeared                                        | Spike on the foot or hand link's accelerometer at the instant of touchdown                                   | Touchdown and grasp detection tens of milliseconds earlier; stiffness scheduling at contact                                                |
| Structural vibration          | Not observed except as current ripple                                                                                   | Observed directly on each link                                                                               | Resonance detection and notch tuning per joint; wear trending per serial number                                                            |
| Base state for balance        | One pelvis IMU, extrapolated through modeled kinematics to the feet                                                     | Pelvis IMU plus leg-link IMUs, so the support polygon and centroidal momentum are observed, not only modeled | Balance controller sees the real foot and shank motion; sim-to-real gap shrinks where it is largest                                        |

**Balance, specifically.** Balance control rests on three estimates: the base (pelvis) orientation and velocity, the centroidal momentum, and the zero-moment point or capture point from the contact forces. Today the first comes from one IMU, the second from the model driven by encoders, and the third from the foot force sensors. Joint IMUs on the shank, thigh, upper arm and torso add measured angular momentum terms for the heaviest links, so centroidal momentum becomes a measurement-weighted estimate rather than a pure model output. The practical effect is a balance loop that tolerates model error: a loose battery, a carried load, a worn gearbox.

**Proprioception, specifically.** The robot's sense of where its own links are and how fast they move is today a single IMU plus 30 encoders through a rigid-body model. Each joint IMU is an independent witness to that model. The consistency residual between the chain estimate and the link IMU is itself a sensor: a diagnostic for mounting, backlash and compliance, and a training signal for learning the parts of the plant the rigid model leaves out.

**What the IMUs do not add.** They do not measure position: a joint IMU integrated gives drift in seconds, so the encoders and the absolute position sensor remain the position source. They do not replace the foot force sensors for contact force. They do not help unless their samples are time-aligned across joints, which is why Distributed Clocks is a precondition rather than an option.

## Reference architecture

The robot becomes six EtherCAT sub-networks: two arms, two legs, the torso and the head, each a ring with Distributed Clocks and its own ring master, joined to the central computer and the perception sensors over one time-sensitive Ethernet backbone.

![reference architecture · central computer, TSN backbone, six sub-networks, perception](images/reference_architecture.png)

reference architecture · central computer, TSN backbone, six sub-networks, perception

Each limb controller is the EtherCAT master for its ring, fuses its joints' IMU data on the ring's clock, and exchanges a compact limb state with the central computer every backbone cycle. The backbone carries three traffic classes: scheduled motion (limb states and commands, highest priority, a reserved window per cycle), perception (bulk, bounded by QoS queues), and best effort (logging, tools, AxonDrive-style test traffic).

**Which joints belong to which ring, and in what order.** The IMU on an actuator measures the link that actuator drives, so the joint one step inward closes its loop on it. That puts the shoulder in the arm ring and the hip in the leg ring, leaves the torso ring as the whole-body base, and gives the head its own ring. On every limb ring the frame order is extremity first: an EtherCAT slave writes its data into the frame as it passes and a slave later in the ring reads it in the same pass, so with the hand first and the shoulder last, the hand IMU informs the wrist, the wrist the elbow, the elbow the shoulder, within one ring cycle and without extra traffic. With single-port Axons on a junction this is simply the port order: port 2 is the hand.

![Six EtherCAT sub-networks on the body, each loop reading from the extremity inward](images/apollo_subnetworks.png)

| Ring                | Members, in frame order                      | Ring master                                    | Notes                                                                             |
|---------------------|----------------------------------------------|------------------------------------------------|-----------------------------------------------------------------------------------|
| Head                | neck pitch, neck yaw                         | head controller (or the whole-body controller) | Own ring so camera stabilization and head motion never share a cycle with a limb  |
| Left arm, right arm | hand, wrist (2), elbow, shoulder (3)         | arm limb controller                            | 7 joints; shoulder IMU on the upper arm closes the loop for the torso-side joints |
| Left leg, right leg | foot (force + IMU), ankle (2), knee, hip (3) | leg limb controller                            | 6 joints; hip actuators sit in the pelvis but belong to the leg chain             |
| Torso               | waist actuators (3), pelvis reference IMU    | whole-body controller                          | The base: limb states are fused here; balance runs here                           |

The electrical view of the same partition: each ring is a controller with the DC reference clock, a junction, and single-port Axons on the junction's ports with the extremity on port 2; the six controllers, the central computer and the perception sensors meet on the TSN switch.

![Electrical view: six EtherCAT rings behind one time-sensitive backbone, junction ports in extremity-first order](images/apollo_electrical.png)

Inside a limb sub-network the wiring is unchanged from today: a junction (Beckhoff CU1128 or the Apptronik splitter board) fans out to single-port Axons, shielded Cat5e, no terminators. What is new is the DC clock on the ring, the limb controller at its head, and the port order. The joint count per limb is the Apollo 2 arrangement as I understand it and is the first thing to confirm against the drawings.

## Joint nodes: what each one carries and computes

Every joint node is an Axon controller with a 6-axis IMU rigidly mounted to the driven link; the differences between joints are in what the local estimator is asked for and what the node reports upstream. Counts assume the Apollo 2 arrangement (7 per arm, 5 in the torso and neck, 6 per leg); confirm against the mechanical drawings.

| Node                   | Qty            | Actuator type                      | Sensors on the node                                                   | Local computation (joint sub-processor)                                                                                             | Reported upstream each cycle                              | Rate                       |
|------------------------|----------------|------------------------------------|-----------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------|----------------------------|
| Neck (pitch, yaw)      | 2              | Rotary, small                      | Motor encoder, APS, IMU on the head link                              | Head attitude and rate (fuse with camera stabilization request); low-stiffness impedance                                            | Head attitude quaternion, rate, joint state               | 1 kHz local, 500 Hz report |
| Shoulder (3 DOF)       | 2 x 3          | Rotary RB-class                    | Encoder, APS, IMU on the upper arm                                    | Upper-arm attitude and angular rate; gravity feed-forward from measured gravity direction; backlash and compliance residual         | Link attitude, rate, joint state, residual                | 1 kHz local, 1 kHz report  |
| Elbow                  | 2              | Rotary                             | Encoder, APS, IMU on the forearm                                      | Forearm rate; vibration monitor (tool and load resonance); gravity feed-forward                                                     | Link rate, joint state, vibration flag                    | 1 kHz local, 1 kHz report  |
| Wrist (2 DOF) and hand | 2 x 2 (+ hand) | Rotary, small; hand linear         | Encoder, APS, IMU on the hand link                                    | Hand attitude; contact and impact detection on grasp; fine impedance scheduling at contact                                          | Hand attitude, rate, contact event with timestamp         | 1 kHz local, 1 kHz report  |
| Waist / torso (3 DOF)  | 3              | Rotary RB-class or linear PB-class | Encoder, APS, IMU on the torso link; pelvis reference IMU on the base | Torso attitude and angular momentum term (heaviest link); pelvis base state; gravity feed-forward                                   | Torso attitude, rate, base state                          | 1 kHz local, 1 kHz report  |
| Hip (3 DOF)            | 2 x 3          | Rotary RB-class                    | Encoder, APS, IMU on the thigh                                        | Thigh attitude and rate; swing-leg angular momentum; gravity feed-forward; backlash residual                                        | Link attitude, rate, joint state                          | 2 kHz local, 1 kHz report  |
| Knee                   | 2              | Linear PB-class or rotary          | Encoder, APS, IMU on the shank                                        | Shank attitude and rate; impact detection (early touchdown); stance stiffness scheduling                                            | Link attitude, rate, impact event with timestamp          | 2 kHz local, 1 kHz report  |
| Ankle (2 DOF)          | 2 x 2          | Linear PB-class                    | Encoder, APS, IMU on the foot, foot force sensor                      | Foot attitude (ground plane estimate); touchdown and liftoff detection; zero-moment point contribution from force and foot attitude | Foot attitude, force vector, contact state with timestamp | 2 kHz local, 1 kHz report  |

**Joint sub-processors to implement.** On the Axon 6.2 (F28375D) the per-joint computation splits across the CLA and the second C28 core; on the F28P65x successor the same split applies with more headroom. The modules are the same on every node, with per-joint parameters:

| Sub-processor                      | Runs on                           | Input                                        | Output                                                  | Rate                  |
|------------------------------------|-----------------------------------|----------------------------------------------|---------------------------------------------------------|-----------------------|
| IMU driver and timestamping        | Second C28 core                   | BMI270 over SPI, DC SYNC0 edge               | Timestamped raw samples on the ring clock               | 1.6 to 6.4 kHz        |
| Attitude and rate filter           | CLA                               | Gyro, accel, gravity prior from the chain    | Link attitude, bias-corrected rate, gravity direction   | 1 to 2 kHz            |
| Gravity feed-forward               | Main core, servo tick             | Gravity direction, link mass model           | Feed-forward effort term                                | 6 kHz (existing loop) |
| Kinematic consistency residual     | Main core                         | IMU attitude vs chain estimate from upstream | Residual and health flag                                | 1 kHz                 |
| Impact and contact detector        | CLA                               | Accelerometer, current, velocity             | Event with ring timestamp                               | 2 kHz                 |
| Vibration monitor                  | CLA                               | Accelerometer                                | Dominant frequency, amplitude, notch recommendation     | 100 Hz report         |
| Identification runner (bench mode) | Main core, commanded by AxonDrive | Test excitation, all sensors                 | Friction, backlash, damping, reflected inertia per unit | Offline               |

## Motion calculations by layer

The principle is thin edge, fat center: a joint computes only what is local and fast, a limb fuses what spans its own joints, and the center owns everything that couples limbs. Each layer runs on its own clock domain, all disciplined to the backbone's 802.1AS time.

| Layer      | Where it runs                                          | Rate                               | Calculations                                                                                                                                                                                                                                                                                           | Consumes                                                | Produces                                                                                     |
|------------|--------------------------------------------------------|------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------|----------------------------------------------------------------------------------------------|
| Joint      | Axon (CLA + C28 cores)                                 | 6 kHz servo, 1 to 2 kHz estimation | Current and impedance loops (existing); IMU attitude and rate filter; gravity feed-forward from measured gravity; impact and contact detection; vibration monitor; consistency residual                                                                                                                | Commands from the limb controller; chain attitude prior | Joint state, link attitude and rate, events, health                                          |
| Limb       | Limb controller (EtherCAT master, one per sub-network) | 1 kHz ring cycle                   | Limb kinematics on the ring clock; fusion of the limb's IMUs into a consistent chain (each link's IMU weighed against the chain); limb Jacobian and dynamics; per-limb motion primitives (reach, swing, step) interpolated to the ring rate; limb-level safety (self-collision envelope, joint limits) | Limb targets from the center; joint states              | Limb state (end-effector pose and twist, link attitudes, contact state), limb momentum terms |
| Whole body | Central computer                                       | 500 Hz to 1 kHz backbone cycle     | Base state fusion (pelvis IMU + leg-link IMUs + kinematics); centroidal momentum from measured link rates; balance control (capture point, momentum regulation); contact scheduling; whole-body inverse dynamics; policy inference                                                                     | Limb states; perception                                 | Limb targets, contact plan, gait phase                                                       |
| Learning   | Central computer, offline and online                   | Episodic                           | Whole-body policy training against the identified plant; per-limb primitive refinement; sim-to-real correction from residuals                                                                                                                                                                          | Logged states, residuals, outcomes                      | Policy weights, primitive parameters, per-joint compensation updates                         |

**Why the split lands where it does.** The joint loop needs the IMU within microseconds of the servo tick and nothing from other joints, so it stays on the Axon. Limb fusion needs several joints' IMUs on one clock and a kinematic model of that limb, but nothing from the other limbs, so it lives at the head of the ring where the DC clock is authoritative. Balance needs the whole body, so it stays central; what changes is that its inputs are measured link states rather than modeled ones.

**What the limb controller is.** A small real-time Linux or RTOS box per limb (an ARM or x86 module with an EtherCAT NIC), or on Apollo's electrical architecture a board in each limb's distribution module. It replaces the splitter board's passive role with an active one. If a per-limb controller is too much hardware for a first step, the same partition runs on the central computer with one EtherCAT port per limb; the clock domains then share one host, which is simpler but loses the per-limb isolation.

## Limb controllers and the whole-body combination

The limbs are combined by a three-layer stack: joints report measured link states up to their limb controller, limb controllers report compact limb states up to the whole-body controller, and targets flow back down, all stamped on the backbone's clock so that the central estimator sees every limb at the same instant.

![three-layer control stack · joint, limb, whole body](images/control_stack.png)

three-layer control stack · joint, limb, whole body

**The limb state message.** Each limb controller sends, once per backbone cycle: end-effector pose and twist in the base frame, each link's attitude and angular rate, the limb's contribution to centroidal angular momentum, contact state with the ring timestamp of the last transition, and a health word (consistency residuals, thermal, faults). About 200 bytes per limb at 1 kHz, 1 Mb/s for four limbs and the head: negligible against the backbone, which is why the backbone's job is timing rather than bandwidth.

**Fusion at the center.** The base state estimator takes the pelvis IMU as before and adds the leg-link IMUs as independent observations of the stance leg's motion, weighted by their consistency residuals. In stance the shank and foot IMUs constrain the base velocity far better than kinematics alone, because they see the foot's actual motion including slip. The centroidal momentum sums each limb's measured term rather than deriving all of it from encoders through the model.

**Balance.** The capture-point and momentum regulators run on the fused base state and the measured momentum; the contact scheduler uses the foot-node contact events, which arrive tens of milliseconds before the force sensor confirms them through the chain. Everything else in the balance controller is unchanged in form; its inputs are better and its model error smaller.

**Training strategy at this level.** Per-limb motion primitives (a reach, a swing, a step) are trained and tested one limb at a time on a fixture, with the limb controller running the code it runs on the robot. The whole-body policy is trained on top of these primitives against a plant model whose per-joint parameters are the identified ones. That is the divide: identification at the joint, primitives at the limb, coordination at the center.

## Timing and synchronization

One clock, three domains: the backbone's 802.1AS time is the grandmaster; each limb controller disciplines its EtherCAT ring's DC reference clock to it; each Axon aligns its sampling and servo tick to DC SYNC0. The result is that an IMU sample on the left foot and one on the right shoulder carry timestamps on the same time base to within about a microsecond, which is what cross-limb fusion needs.

| Domain                  | Mechanism                                                                                             | Sync accuracy                | Cycle                                                   | Notes                                                                                                       |
|-------------------------|-------------------------------------------------------------------------------------------------------|------------------------------|---------------------------------------------------------|-------------------------------------------------------------------------------------------------------------|
| Joint ring (EtherCAT)   | Distributed Clocks; SYNC0 interrupt into the Axon                                                     | under 1 us across the ring   | 1 kHz (today 400 Hz)                                    | Axon 6.2 firmware runs free-run today; DC must be added. The F28P65x HAL already wires the SYNC0 interrupt. |
| Ring to backbone        | Limb controller bridges DC reference clock to 802.1AS                                                 | about 1 us (boundary clock)  | per backbone cycle                                      | The limb controller is a boundary clock: a gPTP slave on the backbone, DC master on the ring.               |
| Backbone (TSN Ethernet) | 802.1AS time, 802.1Qbv scheduled window for motion frames, 802.1Qav or strict priority for perception | about 1 us                   | 1 kHz window                                            | Motion frames get a reserved slot each cycle; perception cannot delay them regardless of load.              |
| Perception              | Same backbone, lower-priority queues, high bandwidth                                                  | 802.1AS timestamps on frames | sensor-native (30 to 100 Hz cameras, 10 to 20 Hz lidar) | Timestamped at capture so fusion with motion state is by time, not by arrival.                              |

**Latency budget, foot IMU to balance controller.** The sum below is the design target for the path that matters most; today's single-bus design has a shorter path but a slower and unaligned one.

| Stage                                              | Budget     |
|----------------------------------------------------|------------|
| IMU sample to Axon estimate (CLA filter at 2 kHz)  | 0.5 ms     |
| Axon to limb controller (next ring cycle at 1 kHz) | 1.0 ms     |
| Limb fusion and limb state assembly                | 0.3 ms     |
| Backbone scheduled window (1 kHz)                  | 1.0 ms     |
| Central fusion and balance update                  | 0.5 ms     |
| Command back down (backbone + ring)                | 2.0 ms     |
| Total, sensor to actuator                          | about 5 ms |

For comparison the current path is one 400 Hz bus with free-run slaves: 2.5 ms per cycle each way, plus up to one cycle of phase uncertainty per joint, so a nominal 5 ms with a 2.5 ms jitter band. The proposed design is no faster in the mean; it is aligned and repeatable, and that is what the estimators and the learned policies need.

**Switch requirements.** A TSN-capable industrial switch with 802.1AS and 802.1Qbv (several vendors; the choice belongs with the A3 network work). Standard switches without TSN give microsecond-class timestamps only with hardware PTP support and no scheduled windows; under perception load they are not adequate for the motion class.

**Fallback without a per-limb controller.** All six rings terminate on the central computer, one EtherCAT port each, each ring with its own DC domain disciplined to the host clock. Simpler hardware, the same joint-level design, and the backbone carries only perception until limb controllers arrive. This is the natural first step and the one the AxonDrive bench can prove.

## Training strategy: divide the identification, not the control

Training each joint separately does make whole-body training easier, provided the per-joint work is identification and compensation rather than control policy. A joint trained to move consistently is a joint whose friction, backlash, damping, inertia and gravity terms are measured and compensated per unit, so that every shoulder behaves like every other shoulder and like the model. Coordination cannot be learned per joint, because whole-body motion is coupled through the dynamics; it is learned once, centrally, on top of uniform joints.

| Level         | What is learned or identified                                                                                                         | Where                                 | Data source                                                                             | Output and where it lives                                                                         |
|---------------|---------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------|-----------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------|
| Joint         | Coulomb and static friction, viscous damping, backlash, reflected inertia, effort scale, gravity term; commutation and sensor offsets | Bench (AxonDrive), per serial number  | Step, ramp, sine, sweep and find-center tests with IMU channels recorded                | The Actuator\_\_Identified parameter set, flashed to the unit; the same values seed the simulator |
| Joint, online | Slow drift of friction and backlash with wear and temperature                                                                         | On the robot, in the background       | Consistency residual and current-vs-velocity statistics                                 | Parameter updates flagged for review, trended per unit                                            |
| Limb          | Motion primitives: reach, retract, swing, step, with their timing and impedance schedules                                             | Limb fixture with the limb controller | Repeated primitives on the fixture; IMU-measured link motion as the quality signal      | Primitive parameters per limb type                                                                |
| Whole body    | Balance and locomotion policy; manipulation policy; contact scheduling                                                                | Simulation first, then the robot      | Simulation on the identified plant; robot episodes with full-state logging on one clock | Policy weights                                                                                    |

**Why this is more repeatable.** A policy trained on a plant that behaves like its model transfers with a small correction; a policy trained on a plant whose joints differ unit to unit learns the differences and transfers poorly to the next robot. Per-unit identification removes the differences before the whole-body stage sees them. The IMUs sharpen this twice: the identification tests measure link motion directly rather than inferring it, and the consistency residual on the robot reports when a unit has drifted from its identified values.

**What AxonDrive contributes now.** The bench tests already produce the per-joint data: step and ramp responses, stall-detected travel, sine tracking, and the checks that keep a test inside the published specification. Adding the IMU channels to the monitor and the result files, and a test template per actuator family that writes the identified parameter set, turns the bench into the first stage of this pipeline. The DUT serial number already on every report is the key the pipeline needs.

**What this does not promise.** Uniform joints make the whole-body problem tractable; they do not make it small. Balance, locomotion and manipulation policies remain central, data-hungry, and dependent on the simulator's fidelity, which is exactly what the identified parameters improve.

## Comparison with Apollo 2 and Apollo 3 as implemented today

The proposed design keeps the actuators, the EtherCAT wiring inside each limb, and the central whole-body controller; it changes the sensing, the clock, the partition of computation, and the backbone. The table is from the firmware and bench work to date and from the A3 network plans as I understand them; rows marked to confirm need checking against the system drawings.

| Aspect                      | Apollo 2 (today)                                                                                            | Apollo 3 (as planned)                                                                       | Proposed                                                                                                          |
|-----------------------------|-------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------|
| Joint sensing               | Motor encoder (A1333), APS (ADMT4000), currents, temperatures; no joint IMU (BMI270 fitted but not enabled) | Same, IMU enablement in progress                                                            | Joint IMU enabled and time-stamped on every Axon                                                                  |
| Body IMU                    | One, at the pelvis                                                                                          | One, at the pelvis                                                                          | Pelvis IMU retained as the reference, plus link IMUs on every joint                                               |
| Proprioception              | Encoders through a rigid-body model                                                                         | Same                                                                                        | Measured link attitude and rate; model and measurement cross-checked every cycle                                  |
| Balance inputs              | Pelvis IMU, encoders, foot force sensors                                                                    | Same                                                                                        | Plus measured link momentum and foot-node contact events                                                          |
| Motor network               | One EtherCAT bus through splitter boards (to confirm: per-limb branches)                                    | Switched 100BASE-T1 automotive Ethernet to the motor controllers (to confirm: TSN features) | EtherCAT ring per limb with DC; TSN Ethernet backbone between limbs                                               |
| Clock                       | Free-run slaves; no DC; master cycle 400 Hz; 2.5 ms phase uncertainty per joint                             | To confirm whether 802.1AS is used on the T1 network                                        | DC on each ring, 802.1AS on the backbone; sub-microsecond alignment body-wide                                     |
| Master                      | Synapse (C++ SOEM), one process; being replaced by Atlas (C with a Python interface)                        | Atlas                                                                                       | Atlas or its successor as the whole-body master; limb controllers as ring masters                                 |
| Joint computation           | Current and impedance loops, thermal and fault handling, 6 kHz                                              | Same                                                                                        | Plus IMU filter, gravity feed-forward from measurement, impact detection, vibration monitor, consistency residual |
| Limb computation            | None (splitter boards are passive)                                                                          | None                                                                                        | Limb fusion, primitives, limb safety on a limb controller                                                         |
| Per-unit identification     | Identified parameters exist in firmware (friction, backlash, damping, inertia); process to confirm          | Same                                                                                        | Standard bench pipeline (AxonDrive) producing and flashing the set per serial number, with IMU-measured motion    |
| Perception network          | Separate from the motor network (to confirm)                                                                | Shared high-speed Ethernet with QoS (as described)                                          | Shared TSN backbone; motion traffic in a scheduled window, perception in QoS queues                               |
| Failure isolation           | A fault on the single bus affects the whole robot                                                           | Per-link switched network                                                                   | A ring fault is contained to one limb; the backbone sees a missing limb state and degrades gracefully             |
| What a test engineer can do | Bench one actuator at a time (AxonDrive); robot-level tests through Synapse                                 | Same, through Atlas                                                                         | Bench a joint, then a limb on a fixture with its controller, then the body; the same test files at each level     |

**Where the proposal is a continuation.** The actuators, their firmware structure, EtherCAT inside the limb, the central controller, and the bench tooling all carry over. The A3 move to switched Ethernet between controllers is the backbone this design needs, provided that network carries time synchronization and a scheduled class for motion; without those two features it is the IMU-less design on faster wire.

**Where it is a departure.** Three things have no counterpart today: a clock shared by every joint, a computing layer at the limb, and a per-unit identification pipeline as a manufacturing step. The first is a firmware feature; the second is hardware and software; the third is process, and it is the one that most changes how the robot is trained.

## Fit with the Apollo 3 plans

The redesign fits A3 because A3 has already chosen most of its shape: per-limb network segmentation for fault isolation, a mixed topology of 100BASE-T1 to the motor controllers with gigabit Ethernet above it, Atlas as the control stack, new motor controllers, and a lighter harness. This proposal adds what those choices leave undecided: a common clock on each segment, a controller at the head of each segment, IMU-measured link motion, and a per-unit identification process. The areas where the two already agree, and the areas where they touch the same decision and must be reconciled, are below.

**Commonality: where A3 and this design are the same thing**

| A3 plan                                                                               | This design                                                            | What follows                                                                                                                                                     |
|---------------------------------------------------------------------------------------|------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Per-limb network segmentation as the hardening approach, instead of redundant cabling | Six rings: two arms, two legs, torso, head                             | Identical partition. The design adds a DC clock and a ring master per segment; the segment boundaries do not move.                                               |
| Mixed topology: 100BASE-T1 single pair to the joints, 1000BASE-T above                | EtherCAT rings at the joints, a high-speed backbone between them       | Maps one to one. T1 carries EtherCAT at 100 Mb/s with an ESC behind a T1 PHY; the gigabit segment is the backbone.                                               |
| Atlas (C, Python interface) replaces Synapse                                          | Whole-body master and ring masters                                     | Atlas is the host for both layers; AxonDrive's C cyclic core (phase 5) should be Atlas, not a parallel effort.                                                   |
| New motor controllers for A3 (F28P65x class, on-chip EtherCAT)                        | DC SYNC0 into the servo tick                                           | The P65 HAL already wires SYNC0; the clock condition is easier to meet on A3 hardware than on Axon 6.2.                                                          |
| Weight: no redundant cable                                                            | No cable added                                                         | IMUs are on the actuators already; the ring controller replaces the splitter's slot rather than adding a box.                                                    |
| Planetary drives in place of harmonic                                                 | Per-unit identification, backlash and compliance residuals             | Planetary gearing has more backlash and less stiffness; measured link motion and per-unit compensation matter more on A3 than on A2.                             |
| A3 control-network physical-layer test strategy (cross-topology fault isolation)      | Ring-per-limb with a port order; DC jitter tooling; regression harness | A segment with its own clock and master is also a segment that can be tested and isolated on its own; the DC validation tooling becomes the T1-era network test. |

**Overlap: decisions both efforts touch, to settle once**

| Decision                    | A3 as planned                                                       | This design needs                                         | Reconciliation                                                                                                                                                |
|-----------------------------|---------------------------------------------------------------------|-----------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------|
| The gigabit backbone switch | 1000BASE-T between segments; TSN not stated                         | 802.1AS time and an 802.1Qbv scheduled window for motion  | Add TSN to the A3 switch requirement now; without it the limb clocks cannot be aligned and the design degrades to the IMU-less one on faster wire.            |
| Joint link protocol over T1 | EtherCAT driver undecided; SOEM may carry over                      | EtherCAT with Distributed Clocks on each joint segment    | Decide EtherCAT over T1 (ESC + T1 PHY). Plain Ethernet to the joints would move clock sync to 802.1AS in every joint, a heavier load on the motor controller. |
| The per-limb device         | A segment implies a per-limb distribution or splitter successor     | A ring master with the DC reference clock and limb fusion | Make them one device: the limb controller is the A3 segment device, with compute, not a passive splitter.                                                     |
| Atlas architecture          | One master                                                          | Several EtherCAT domains and a limb-state interface       | Scope Atlas for multiple domains and the limb-state message from the start; review the Atlas code base for where ring masters sit.                            |
| IMU firmware                | BMI270 enablement on Axon 6.2 now; new A3 controller firmware later | The same driver, filter and residual modules on both      | Keep the IMU modules in the shared firmware library so the 6.2 work ports to the A3 controller unchanged.                                                     |
| Test tooling                | AESCANS does not carry over to T1; new strategy in draft            | AxonDrive bench, regression harness, DC tooling           | AxonDrive carries over if the joints stay EtherCAT; its DC and jitter tooling is the first T1-capable network test.                                           |

**Verdict for A3.** The design is the A3 segmentation plan with three decisions taken early: TSN on the backbone, Distributed Clocks on the joint segments, and the segment device as a limb controller. None of the three adds weight or cable; all three are far cheaper to decide before the A3 harness and switch are specified than after.

## Migration path and open questions

The path runs from one joint on the AxonDrive bench to one limb on a fixture to the body, proving at each step the two things the design rests on: a common clock and measured link motion. Each step is useful on its own.

1.  **One joint, IMU enabled, free-run** (bench, now). Enable the BMI270 on the Axon, publish its samples in the TxPDO, record them beside position and current in AxonDrive's monitor and result files. Proves the sensor, the mounting, and the data path; gives the first IMU-measured step and sine responses.

2.  **One joint, DC enabled** (bench). Add Distributed Clocks to the 6.2 firmware: enable DC in the ESI and object dictionary, service SYNC0, align the servo tick and the IMU sampling to it. Prove with AxonDrive that the sample timestamps are stable to the microsecond against the master's clock. This is the single most important firmware item in the plan.

3.  **Three joints on one ring** (bench, CU1128 junction). The three-motor synchronization work already planned: timed and parallel tests, a profile step, cross-joint IMU consistency on one clock. Proves limb-level fusion in miniature.

4.  **One limb on a fixture with a limb controller**. The limb controller runs the ring and the limb fusion; AxonDrive drives it through the limb-state interface rather than joint by joint. Proves the limb layer and the backbone message.

5.  **Two limbs over a TSN switch**. Two rings, one backbone, perception traffic injected as load. Proves the scheduled window and the boundary clocks under load.

6.  **The body**. Atlas (or its successor) as whole-body master over the backbone; balance running on fused state. Compare against the single-bus robot on the same motions with the same logs.

- [ ] Confirm the joint count and actuator type per limb against the Apollo 2 drawings

- [ ] Confirm whether the Apollo 2 splitter boards already branch per limb, and whether the A3 T1 network carries 802.1AS and a scheduled class

- [ ] Confirm that the LAN9252's SYNC0 pin is routed to the F28375D on the 6.2 board (schematic); if not, DC waits for the P65 generation or a GPIO sync line

- [ ] Decide the limb controller hardware, or start with all rings on the central computer

- [ ] Choose the TSN switch together with the A3 network work

- [ ] Define the limb state message and the per-unit identified parameter set as interface documents, so the bench pipeline and the robot software agree on them

- [ ] Review the Atlas code base for where the ring masters and the limb layer would sit

**Open technical questions.** Whether the BMI270 sampling can be slaved to SYNC0 or must be timestamped after the fact; what the F28375D's remaining headroom is once the IMU filter and the residual run on the CLA; whether the gravity feed-forward from the link IMU is stable enough in motion to replace the chain-derived term, or should blend with it; and how much the leg-link IMUs improve base velocity estimation in practice, which only the step-6 comparison will answer.

## AxonDrive roadmap to this architecture

AxonDrive reaches the architecture in six phases of about 16 weeks for one engineer, and the first phase is the one that protects the Axon motion firmware while the IMU code goes in: a regression harness that proves every existing move still behaves before any IMU-bearing build is accepted.

![AxonDrive roadmap · six phases, five gates, about 16 weeks](images/axondrive_roadmap.png)

AxonDrive roadmap · six phases, five gates, about 16 weeks

**Phase 1 in detail: the IMU regression harness (2 weeks).** The harness answers one question for every firmware candidate: does the actuator still move exactly as the released firmware moved it? It does this by comparing a candidate's run of the existing tests against a golden run recorded on the released firmware, channel by channel, inside stated tolerances, on the same serial number.

| Work item              | What it is                                                                                                                                                                                                                            | Estimate |
|------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|----------|
| Golden run capture     | A --golden option on the Test page: runs the regression suite and stores the per-cycle CSV, the step details and the firmware identity under golden/\<serial\>/\<test\>/                                                              | 1 day    |
| Tolerance compare      | A compare step: aligns candidate and golden CSVs on the test clock, scores position tracking, settling time, peak current, stall positions and step outcomes against tolerances in the test JSON; PASS/FAIL per channel in the report | 3 days   |
| Regression suite       | tR01 rotary and tR02 linear: step, ramp, sine, sweep, find center, home, de-energize, taken from t003/t004 and tL01/tL02 with tolerances added (position 1 deg or 0.5 mm, current 10 %, settling 20 %)                                | 1 day    |
| IMU channels           | The BMI270 fields added to the alias maps, the monitor, the simulator and the result files; a tIMU01 test that records them during the suite without asserting on them yet                                                            | 2 days   |
| IMU sanity checks      | Assertions on the new channels: gravity magnitude 9.8 m/s² at rest within 3 %, gyro consistent with encoder velocity during the sine within 5 %, no dropouts at the frame rate                                                        | 2 days   |
| Firmware identity gate | The report records git revision and semantic version; a candidate is compared only against a golden of the same actuator type and serial; mismatch refuses the compare                                                                | 0.5 day  |
| Bench runs and tuning  | Three golden captures per unit, tolerance tuning until released firmware passes against itself every time                                                                                                                             | 1 day    |

Total about 10 working days. The gate G1 is then mechanical: the IMU firmware candidate runs tR01/tR02 and tIMU01 on both bench units and passes the compare; nothing merges on the firmware side until it does. The same harness later gates DC (phase 4) and every subsequent firmware build.

**The remaining phases.**

| Phase                   | Weeks | Deliverables in AxonDrive                                                                                                                                          | Gate                                                                                                            |
|-------------------------|-------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------|
| 2 Multi-node master     | 3     | One master per node on one bus through the CU1128; node selection in tests and moves; calibration keyed by serial; three simulated nodes; per-node simulator views | G2: three motors commanded and read in one frame, 400 Hz, no WKC misses over 10 minutes                         |
| 3 Synchronized moves    | 2     | wait_for sync labels in the engine; the profile step with per-node tracks; the editor's timeline view; a cross-joint IMU consistency check as a test primitive     | G3: a profile runs a rotary and a linear together from one clock and the report shows both tracks               |
| 4 DC validation tooling | 2     | SYNC0 timestamp capture, clock-offset and jitter display per node, pass criteria in a tDC01 test; the regression harness re-run on DC firmware                     | G4: SYNC0 alignment under 1 µs across three nodes, regression green                                             |
| 5 C cyclic core         | 4     | The cyclic exchange and fixed-point decode moved into a C extension (or Atlas), process image in shared memory, Python above it unchanged; the simulator kept      | G5: 10 nodes at 1 kHz, no misses, GUI responsive                                                                |
| 6 Limb fixture mode     | 3     | The limb-state message as a test interface; 7-node tests; a limb controller in the loop with AxonDrive as its client                                               | G6: one limb runs a primitive from AxonDrive through its controller with IMU-measured link motion in the report |

Phases 2 and 3 are the three-motor work already planned and can start as soon as the junction arrives; phase 4 waits on the DC firmware; phase 5 waits on the Atlas review; phase 6 waits on limb controller hardware or the central-computer fallback.
