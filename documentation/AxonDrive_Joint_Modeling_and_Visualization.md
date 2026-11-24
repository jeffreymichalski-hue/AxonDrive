# AxonDrive Joint Modeling and Visualization - Discussion Record and Path Forward

*Jeff Michalski, Senior Robotics Systems Engineer, Apptronik - jeffreymichalski@apptronik.com - November 24, 2026. AxonDrive 0.8.81.*

## 1. Purpose

This document records the discussion that led to the kinematic chain in AxonDrive 0.8.81 (the torso rig's hip rotary and bow joint, with the external VN-100 riding the chain in the simulator), states the scope for the next step - a formal description of the robot's joints and linkages, and a window that visualizes them together with the IMU and kinematic tracking data - and gives a recommended path forward with a development plan sized for a new engineer joining the project.

Sections 2 and 3 are the conversation, lightly edited for typos. Section 4 is what 0.8.81 already provides. Sections 5 to 8 are the recommendation, the plan, the risks and a proposed configuration schema.

## 2. The discussion

**Mich:** Why is the selected IMU still present?

**Claude:** Because it isn't the USB sensor - it's the simulated rotary board's IMU. The simulator models the Axon board on MR_003 as having a VN-100 on its UART, read over EtherCAT (that is what the label says: *EtherCAT, MR_003 (UART)*), the same way a real Axon board with a VN-100 wired to it would show. It is the IMU that rides the motor in the step tests (tS_R001, the default selection in every test), so under `--sim` it is always there while MR_003 is selected, and it stays selected because the system configuration's monitor block names it (`imu:serial:100425`).

So the two tabs are: *Simulated VN100 - simulator (100426)* = the stand-in for a USB sensor; *VectorNav VN100 - EtherCAT, MR_003 (UART) (100425)* = the stand-in for a board-mounted sensor. Neither depends on anything being plugged in; on the real rig the EtherCAT one appears only if the board actually reports an IMU, and a USB VN-100 appears only when plugged in.

If you would rather the simulator not model the board IMU - say, to rehearse the rig as it is today - I can add a `--sim` option that leaves it out, but the step tests and the default selection would then have no IMU to record under simulation.

**Mich:** In the current system there is only one VN-100 IMU. It is an external IMU, not in the Axon motors. It is mounted on the torso at position (0, 1200, +100) mm X, Y, Z. The origin (0, 0, 0) is the center of rotation of the rotary motor at the bottom of the torso. Facing the same way as the torso, X is to the right, Y is up, and +Z comes out of the torso by the right-hand rule. The IMU measures the step response in both rotation and the linear translation that bows the torso up and down, like a person bending over at the belly. The roll point of that joint is just above the rotary rotation, which works as the humanoid robot's hip rotation.

**Claude:** That changes the simulator and the defaults, not the real-rig code - on the rig the only IMU tab will be the USB VN-100, since no Axon board reports one. So for 0.8.81:

- *Simulator: one external VN-100, riding the torso.* The simulated board IMU on MR_003 goes away; the simulated VN100 (serial 100426) becomes the torso sensor and follows the robot's kinematics: the rotary (hip yaw, at the origin) turns it about Y, the linear pair (bow) pitches it about the belly joint just above, so with the mount at (0, 1200, +100) a yaw step swings it on a 100 mm circle in the X-Z plane and a bow step swings it on a ~1200 mm arc forward and down. Its accelerometer, gyro and attitude come out of that motion, so the Monitor's IMU rows move during both halves of the demo, and the step analysis has something real to measure. The default selection in the tests and configurations moves to `imu:serial:100426`.
- *Robot frame in the configuration and the Monitor.* Your frame - origin at the rotary's center of rotation, X right, Y up, Z out of the torso - goes into the system configuration with the IMU mount and the bow pivot, and the 3-D track, the lever boxes and the log's position are shown in that frame instead of the tracker's x-forward / z-down one. Arm mode's lever is then simply the mount position, so nobody types (0, 1200, 100) into the lever boxes by hand.
- *Analysis.* A yaw step reads from the IMU's heading (deg), a bow step from its pitch (deg) and from the position estimate along the arc (mm), so both tables carry the figures you will want to show.

Two numbers I need to model the bow, and one confirmation: the bow pivot's height above the rotary center (mm) - "just above" could be 50 mm or 300 mm, and it sets the arc; how linear travel maps to bow angle - the actuator's moment arm about the pivot (mm per radian), or degrees of bow per mm of travel at mid-stroke; and that Group A = ML_001 + ML_002 (the coupled pair), MR_003 is the hip rotary, and what the linear "top limit" is that the test sends the torso to before the rotary steps.

**Mich:** ~50 mm. In the future, would a URDF model help?

**Claude:** 50 mm noted. A URDF would help, yes - for exactly the part I would otherwise be guessing. It gives the joint origins and axes (hip yaw at the origin, the bow pitch joint 50 mm up), the link frames, the joint limits and, if the IMU is in it as a link, the mount frame - so the simulator could run forward kinematics straight off it instead of my hand-written yaw-then-pitch chain, and the Monitor's robot frame and the IMU mount would be read from the file rather than typed into the system configuration. It would also carry forward to the real robot later: same loader, different file.

The one thing a URDF does not carry on its own is the linear-to-bow mapping. URDF is a tree, and the pushrod from the linear pair to the torso is a closed loop, so the bow joint will be in the file as a revolute joint but the actuator's relation to it will not be - unless the CAD export included the actuator's two anchor points (one on the base, one on the torso) as links or fixed frames, in which case the geometry is all there and I compute travel-to-angle from the anchors. So: a URDF with the IMU and the actuator anchor frames in it is the best input. If the URDF lacks the anchors, I still need the actuator's moment arm about the pivot (mm per radian) or degrees of bow per mm at mid-stroke.

Until one of those arrives I will put the bow geometry in the system configuration as numbers (pivot 50 mm, arm 150 mm as a placeholder: ±30 mm ≈ ±11.5°), so the simulator runs now and the real values drop in without a code change. The URDF loader can then replace those fields when you have the file. Standard .urdf (XML) or xacro - either is fine; a xacro I would have to expand first, so plain URDF is simpler.

**Mich:** If I gave you an STL 3-D model, could you extract the dimensions you need from the STL file?

**Claude:** Partly. An STL is just a triangle mesh - no joints, no frames, no part names - so:

- *Yes, from the geometry alone:* the bounding box and overall dimensions; the position of any feature I can recognize in the mesh - a bore (the pivot's axis and center from the hole's cylinder), a mounting pad (the IMU's location from its flat face and screw holes), the rod ends of the actuator (from the clevis holes). Distances between features - pivot height above the rotary axis, the actuator's two anchor points, the IMU mount relative to the pivot - all follow, and the moment arm about the pivot drops out of the anchor points.
- *Not from the STL:* which triangle belongs to which part. If the whole torso comes as one merged mesh I would have to pick the features out by shape, which works for round holes and flat pads but needs me to know roughly where to look - your description is enough to orient and find them. Also nothing about motion: which bodies move relative to which is for you to tell me.

What makes it easy: separate STLs per body - base/rotary, torso, the actuator rod or at least its two attachment lugs, the IMU bracket - exported in the same coordinate system (the assembly's), in mm. Then each file's position is already in the robot frame, the pivot hole and the two anchor lugs are unambiguous, and I can hand back the four numbers the simulator needs (pivot height, both anchor points, IMU mount) plus a sketch of what I measured so you can check it against the CAD. If the CAD can export STEP instead of STL, that is better still: STEP keeps the parts and their names, and often the assembly's mate axes.

**Mich:** How about IGES or a SolidWorks model? Do you understand those file formats?

**Claude:** In order of usefulness:

- *SolidWorks native (.SLDPRT / .SLDASM)* - no. It is a proprietary binary container; without SolidWorks itself nothing here can open it. Don't send those.
- *IGES* - readable in principle (a documented text format of surfaces and curves), but it is the old one: no solids, no part names, surfaces come trimmed into patches, and assemblies flatten. I would be fishing for cylinder patches to find hole axes. It works but it is the hard way.
- *STEP (AP214 or AP242)* - yes, and this is the one to export. It is text, it keeps the solids, the part names and the assembly tree, and every hole is a `CYLINDRICAL_SURFACE` with its axis and center written out, every pad a `PLANE` with its origin and normal. I can parse those entities directly (no CAD kernel needed - I am reading positions and axes, not rebuilding geometry) and pull the pivot bore, the two actuator lugs and the IMU mount pad as numbers in the assembly's frame.
- *Best of all: SolidWorks' URDF exporter* (the SW2URDF add-in, free from ROS). You pick the links and joints in the assembly, it writes the URDF with joint origins and axes, plus an STL per link in the right frames. That gives the simulator the kinematic chain directly, and the mesh files for the anchor points if the actuator is a link. If the exporter is installed, or installable on the CAD machine, that is an hour of work on your side and saves me the measuring.

So: STEP of the assembly if you want me to measure, URDF if you want the chain delivered. Either way, export with the origin where you described it - the rotary's center of rotation, X right, Y up, Z out of the torso - or tell me the offset and I will move it.

**Mich:** For now just do your best. This is what the Configure window's Joints sheet is going to do in future versions.

**Claude:** Done as 0.8.81 - see section 4: a hand-written chain in `src/kinematics.py`, read from the system configuration's `robot_model` block, with the simulator's VN-100 riding it, the Monitor's 3-D track in the robot frame and the simulator's true path drawn under the IMU's estimate so the two can be compared. The Joints page is the natural home for editing that block; the rest of this document is about how it should grow.

## 3. The scope

**Mich:** We need to formalize a method for describing mechanical linkages and joints within AxonDrive that works within or extends the existing system configuration .json file. It is OK to introduce a new file format like URDF or STEP, but the scope is to build a new display window that visualizes and simulates 3-D joints and movement, and combines that simulation view with the IMU and kinematic tracking data.

My plan is not to develop a new 3-D simulation capability but to build off open-source projects like ROS and RViz, or others, for the mechanical visualization. We are not trying to design, redesign or improve 3-D joints within AxonDrive; the scope is to tune existing joint designs for smoother, repetitive motion using IMU tracking data, and to diagnose joint issues using the Monitor, the Analyze window and the tracking data.

## 4. Where AxonDrive 0.8.81 already stands

| Piece | What it does today | Limits |
|---|---|---|
| `robot_model` block in the system configuration (`src/syscfg.py`, `src/kinematics.py`) | A small tree in the robot frame: joints with id, label, type (`revolute` or `pushrod`), origin, axis, driving motor(s); one IMU mount on the last link. `kinematics.DEFAULT` is the torso rig: hip yaw at the origin (MR_003), bow pivot 50 mm up driven by ML_001 + ML_002 through a pushrod, IMU at (0, 1200, +100) mm. | Hand-edited JSON; one IMU; the pushrod's 150 mm arm is a placeholder; no limits, no link geometry, no meshes. |
| Forward kinematics (`kinematics.joint_angles`, `imu_pose`) | Joint angles from the motors' positions relative to their Find Home centers; the IMU's orientation and position for those angles. | Serial chain only; the pushrod is linearized (angle = travel / arm). |
| Simulator (`src/sensors.py` SimImu) | The simulated VN-100 rides the chain: attitude, rates and accelerations come from the motion, and it also reports its true position (`true_pos_mm`). | Simulator only - the real VN-100 has no truth. |
| Monitor window (`src/gui_monitor_panel.py`) | One window for the motors and the IMUs; selections saved in the configuration and the tests; 3-D track in the robot frame with arm mode (lever = IMU mount), the simulator's true path dashed under the estimate; zoom, auto-zoom, keep tracks. | One source per chart (IMU and motor signals cannot yet be overlaid); the track is the IMU's estimate, which drifts in shaker/free mode. |
| Analyze window (`src/gui_analyze.py`) | Step-response analysis of a result: rise, overshoot, settle, a second-order fit, PD tuning suggestions; per-test pass/fail criteria. | One step at a time; no repeatability across steps; no comparison of the IMU against the chain. |
| Test engine (`src/testplan.py`, `src/gui_test.py`) | `monitor` step switches the Monitor during a run; torso demo `tD_TORSO_001`: homes, five linear ±30 mm steps, to the top, five rotary ±25° steps. | - |

The lesson from the 3-D track question is the one that shapes the recommendation: the IMU can give attitude and rate well, but *position* has to come from the chain (attitude × geometry), not from integrating accelerations. Everything below keeps the kinematic model as the source of position and uses the IMU to measure how the real joint departs from it.

## 5. Recommendation

### 5.1 Describe the robot in two layers: URDF for the geometry, the system configuration for the actuation

Keep `robot_model` in the system configuration .json as the authoritative, hand-editable description of the rig, and let it name a URDF for the parts a URDF is good at. The split follows ROS practice (URDF plus a separate transmission/calibration description), so the same files work in RViz and in AxonDrive.

- **URDF (optional, referenced by `robot_model.urdf`)** carries the kinematic tree: links, joints with origins, axes and limits, visual and collision meshes, and the IMU as a fixed link where the CAD export includes it. Parsed with the standard library's `xml.etree`, so AxonDrive keeps its no-dependencies rule; meshes are only read by the viewer.
- **The system configuration** carries what a URDF cannot express or that is specific to the bench: the motor-to-joint mapping (which Axon id drives which joint, sign and gear ratio), the closed-loop pushrod (the actuator's two anchor points, from which travel-to-angle is computed exactly - replacing the placeholder arm), the IMU mounts (several, each with position, orientation and which link it is on), and the calibration (the Find Home center of each joint, so angles are in the URDF's zero). Where both files describe a joint, the configuration overrides per joint id.
- **STEP is a source, not a runtime format.** The URDF comes from SolidWorks through SW2URDF, or the numbers are measured from a STEP export once and written into the configuration. AxonDrive never parses CAD at run time.

A new **Joints page** in the Configure window edits this block: a table of joints (id, type, driving motors, origin, axis, limits, source URDF or configuration), the IMU mounts, a *Describe* button that prints the chain the way `kinematics.describe` does, and a live readout of each joint's angle from the motors - the page that was named in the discussion.

### 5.2 Visualize with RViz 2 through a thin bridge; AxonDrive stays ROS-free

Build the 3-D view on ROS 2 and RViz 2, as planned, but do not import ROS into AxonDrive. AxonDrive publishes its state over a small local stream (UDP datagrams of JSON, standard library, 100 to 200 Hz): joint angles, the motors' commanded and measured positions, every IMU's attitude, rates and accelerations, and the Monitor's track (the estimate, and the simulator's truth when there is one). A small ROS 2 node, `axondrive_bridge` (rclpy, in its own ROS environment), turns the stream into `sensor_msgs/JointState` (through `robot_state_publisher` and the URDF into `/tf`), `sensor_msgs/Imu`, `nav_msgs/Path` for the tracks and `visualization_msgs/Marker` for the mount and lever. A checked-in RViz configuration (`ros/axondrive.rviz`) shows the robot model with its meshes, the IMU frame, the estimated and true paths, and the joint angles. The launch screen's menu gets a **Robot view** item that starts the bridge and RViz when ROS is present.

Why a bridge rather than rclpy inside the application: AxonDrive stays runnable on lab PCs that have no ROS (AL-0427 runs the Sifos stack); the 5 ms EtherCAT loop never shares a process with a ROS executor; and the same stream can feed Foxglove, a browser view for AxonFleet, or a logging tool later without touching AxonDrive again.

Alternatives weighed:

| Option | For | Against | Verdict |
|---|---|---|---|
| RViz 2 via bridge (recommended) | Standard; meshes, TF, IMU, Path and Marker displays exist; industry tooling; same URDF as the robot | ROS 2 install on the viewing PC (Humble on Ubuntu 22.04, Jazzy on 24.04) | Primary |
| Foxglove | Reads URDF, 3-D plus time-series panels in one window, connects over WebSocket, no ROS install needed | Licensing for commercial use must be checked; another vendor's app | Keep as an option; the bridge can speak its WebSocket protocol |
| Browser view (three.js `urdf-loader`) served by AxonDrive | No native dependencies; fits the AxonFleet web application | New code to maintain; no plots unless written | Later, for AxonFleet |
| In-process Python viewer (`yourdfpy` / `trimesh` / `vedo`) | Same process, URDF-native | Adds numpy, trimesh and an OpenGL stack to a standard-library application | No |
| MuJoCo / PyBullet | Physics | We are not simulating joint dynamics; out of scope | Not now; revisit if offline tuning against a plant model is wanted |
| Extend the Monitor's Track3D to draw the chain as a wireframe | A week of work; no dependencies; useful in the simulator and the tests | Not a 3-D viewer; no meshes | Do it as a stopgap and a fallback where ROS is absent |

### 5.3 Make the IMU-versus-chain residual the diagnostic

The purpose is tuning and diagnosis, so the analysis is where the value is. Three additions to the Analyze window and the Monitor:

1. **Overlay** - IMU channels and motor signals on one time axis (today each chart has one source): commanded position, encoder position, IMU attitude and rate for the same step, in the Settings' units.
2. **Repeatability** - the step metrics (rise, overshoot, settle, steady-state error) for every step of a run, with mean, spread and trend across the five-step sequences the demo test already makes; pass/fail criteria extended with a spread limit.
3. **Chain residual** - the difference between the IMU's measured attitude and rate and what the chain predicts from the encoders (`kinematics.imu_pose`). A clean joint gives a residual near zero; backlash shows as a lag and a dead band at each reversal, compliance as a residual proportional to load, a loose or misplaced mount as a constant offset, ringing as oscillation in the rate residual at a frequency the second-order fit reports. The residual, plotted and tabulated per step, is the diagnostic; the existing PD suggestion is the tuning aid.

### 5.4 What is not in scope

No new 3-D engine, no physics simulation, no joint design tools, no editing of meshes. The simulator keeps the simple kinematic model it has; its job is to exercise the software, not to predict the rig.

## 6. Development plan

Sized for one engineer joining the project full time, with Mich as reviewer and the rig's owner. Weeks are elapsed; each phase ends in a numbered AxonDrive drop with its tests, help pages and documentation, the way every drop is made today.

| Phase | Weeks | Work | Done when |
|---|---|---|---|
| 0 - Onboarding | 1-2 | Run the simulator and the torso demo; Training 1 and 2 and the Test Writers' Manual; `simulation/test_gui_stubs.py` and `pytest simulation/` green locally; read `kinematics.py`, `sensors.py`, `gui_monitor_panel.py`, `gui_analyze.py`; one small fix merged. | First drop delivered through the catch_up.sha256 routine. |
| 1 - Model | 3-5 | Extend `robot_model`: several IMU mounts, pushrod anchors (exact travel-to-angle), limits, calibration offsets; URDF import with `xml.etree`; the Joints page; the simulator reads the full model; tests. | The torso rig described from a file; `describe` and the Joints page agree with the drawings and the mount pictures. |
| 2 - Robot view | 6-9 | State stream from AxonDrive; `axondrive_bridge` ROS 2 node; `robot_state_publisher` with the URDF; RViz configuration with model, IMU, paths and markers; *Robot view* on the launch screen; the Track3D wireframe fallback. | A yaw and a bow step on the rig shown live in RViz with the IMU's estimate and the chain's pose side by side. |
| 3 - Tuning and diagnosis | 10-14 | Multi-source overlay chart; repeatability metrics and criteria; chain residual in the Monitor and the Analyze window; a diagnosis table (lag, dead band, offset, ringing) per step; report export; the torso demo updated. | A deliberately loosened joint is identified from the residual; the demo test's report carries the figures. |
| 4 - Hardening and training | 15-16 | Training part 3 (Joints, Robot view, Analyze); help pages; documentation and PDFs; release 0.9. | 0.9 tagged. |

About four months full time, or six to seven months at half time. Skills needed: Python 3 and Tk, rigid-body kinematics (rotation matrices, frames), basic ROS 2 (topics, TF, RViz), and comfort with the bench. SolidWorks and SW2URDF experience is useful for phase 1 but can be borrowed from mechanical engineering.

## 7. Risks and open items

- **ROS 2 on the lab PCs.** The distribution must match the Ubuntu release (Humble for 22.04, Jazzy for 24.04); AL-0427 also carries the Sifos stack, so a ROS install there is a change to a production tool. The bridge design makes ROS optional per PC, and the wireframe fallback covers a PC without it.
- **The pushrod closed loop.** Exact travel-to-angle needs the two anchor points. Until the URDF or the STEP measurement arrives, the 150 mm placeholder stays and the bow angle in the model is approximate.
- **IMU time alignment.** The USB VN-100 is read on its own clock; the EtherCAT telemetry on the master's. The residual needs both on one time base - a fixed offset calibrated from a sharp step is enough for the bench; Distributed Clocks is the long-term answer on the robot.
- **Mount geometry.** The chain's IMU mount (position and orientation) must be confirmed against the rig - pictures or a dimensioned drawing of the mount are pending.
- **CAD export.** SW2URDF needs SolidWorks on a machine with the add-in; otherwise a STEP export of the assembly in the robot frame.

## 8. Proposed `robot_model` schema (phase 1)

```json
"robot_model": {
  "frame": "origin at the hip rotary's center of rotation; X right, Y up, Z out of the torso",
  "urdf": "models/torso_rig.urdf",
  "joints": [
    {"id": "hip_yaw", "label": "Hip rotation", "type": "revolute",
     "origin_mm": [0, 0, 0], "axis": [0, 1, 0], "limits_deg": [-90, 90],
     "drive": {"motor": "MR_003", "sign": 1, "ratio": 1.0}},
    {"id": "bow", "label": "Torso bow", "type": "revolute",
     "origin_mm": [0, 50, 0], "axis": [1, 0, 0], "limits_deg": [-20, 35],
     "drive": {"motors": ["ML_001", "ML_002"], "type": "pushrod",
               "anchor_base_mm": [0, -40, 120], "anchor_link_mm": [0, 180, 95],
               "arm_mm": 150, "note": "arm_mm is used only when the anchors are absent"}}
  ],
  "imus": [
    {"key": "serial:100426", "link": "bow", "mount_mm": [0, 1200, 100], "mount_rpy_deg": [0, 0, 0]}
  ],
  "calibration": {"hip_yaw": {"center_rad": 0.0}, "bow": {"center_mm": 0.0}}
}
```

Rules: a joint that is in the URDF takes its origin, axis and limits from there unless the configuration repeats them; `drive` and `imus` always come from the configuration; `calibration` is written by Find Home and never by hand. The current 0.8.81 block (`motor`/`motors`, `imu.mount_mm`) stays readable, so existing configurations load unchanged.
