# The Configure Window

*The sidebar of the Configure window, in the style of QGroundControl's Vehicle Configuration: what each item is, what works today, and what is planned.*

## The sidebar

Choose **Configure** on the launch screen and the application opens **on the Robots page** - the robot comes first - with a list down the left, like QGroundControl's Vehicle Configuration view. Click an item to open its page. The line under the banner says what the page is for; on the Motors pages it also carries the tabs **Enable** and **Move**.

The items are: **Overview, Connection, Robots, Motors, Moves, Joint, Sensors, Battery, Collision, Failsafes, Failure Injection, Drive Modes, Joystick, Radio, Return & Dock**; under the divider **Parameters, Firmware, Test** and **Monitor**. User mode shows only Test and Monitor.

The box at the top, **Search configuration...**, filters the list as you type. It matches an item's name and keywords, the explanation of its page, and the name and explanation of every parameter that page holds: type `deadman` and Failsafes is left; type `kp` and Drive Modes. **Esc** clears the box.

Some pages are built from parameters: each parameter is a row with its name, a one-line explanation, its value (type a new one and press Return) and its default. A value you change is stored in the system configuration and shows at once on the other pages and in the Parameters page. Pages that are not built yet say **Coming soon** and list what is planned for them.

## Overview

A summary of the robot: its picture and name, the system configuration it came from, how many motors were found, and a **readiness** list - Ethernet interfaces connected, motors selected and running, link healthy, robot chosen, system configuration saved. Under it the motors, each marked selected or found but not selected. It is redrawn every time you open it.

## Connection

The EtherCAT interfaces. Tick the Ethernet interfaces that have motors on them (or the simulator) and press **Connect**; one master opens per interface and scans its bus. The slave table lists every device found, and each motor gets an id. The page has a vertical scrollbar for a small window. It only connects: the **Connect** button at the top right does the same and, when the scan ends, opens the **Robots** page, where the robot is identified, its system configuration loaded and the motors selected. The motor names and the system configuration controls (Load, Browse, Save) are on the Robots page now. (This page was called Ports, then Connect.)

## Select

The node table moved to the foot of the Robots page in 0.8.29 (see the Robots guide): tick the motors, name them, group the coupled ones, and press Select and Read Node Information there. The Robots page's Apply does the same selection by itself.

## Motors

Enable and disable the drives, reset faults, and set the gains a drive holds with. One tab per selected motor; the tab that is showing is the motor the Moves and Monitor pages act on.

## Moves

Define a move (ramp, hold, sine: limits, speed, amplitude, period, gains), run it by hand with Go and Stop, Find Home and Go Home, and **Save as move** to add it under a name to the motor's moves in the system configuration, which tests then reference. Moves was a tab of Motors until 0.8.29; it is its own page now.

## Joint

A joint is what moves: one motor, or coupled motors that act as one. The page lists the joints of the loaded configuration (coupled groups with their members and allowed skew, and the single motors) with their travel. Planned: a name per joint, joint travel limits in joint units, kinematic sign and ratio per motor, and the order of joints along a robot.

## Sensors

The robot's IMU, laid out as QGroundControl's Sensors setup lays out a flight controller's, with the wording changed to the robot IMU. The page finds an IMU in the EtherCAT fields of a selected board (`imu__` fields: a VectorNav VN100 on the board's UART; the SPI IMUs join when their board fields are known) or on a USB serial adapter (a VN-100 spoken to directly).

**The top row and the IMU tabs.** `Rescan` looks on the selected boards and on the USB ports (`/dev/ttyUSB*`, `/dev/ttyACM*`, every baud rate; a sensor from a robot runs at 460800, a fresh one at 115200). The USB fields let you open a port by hand: port, baud (`auto` finds it), the stream rate (20-200 Hz), `Connect`, `Disconnect`, `Set rate`. Under the row, **one tab per IMU** (as the Move page has one per motor), named with the IMU and its interface (EtherCAT and the hosting board, or USB with the port and baud); the tab chosen is the IMU the page shows and calibrates, and the line under the tabs is its status (OK, no data, reference-frame faults, packets dropped, the stream rate on USB), serial number and firmware. Changing tab stops a calibration that is running. The first time the page is shown it scans the USB ports by itself. A permission error on the port means your user is not in the `dialout` group (`sudo usermod -aG dialout $USER`, then log out and in); `python tools/imu_probe.py --serial /dev/ttyUSB0 auto` checks a sensor from the terminal.

**The sensor cards** (left): **GYROSCOPE**, **ACCELEROMETER**, **ZERO ATTITUDE**, each with a circle that is filled green when calibrated and empty otherwise, *Calibrated* or *Uncalibrated* under it (red on a reference-frame fault), `Calibrate` (`Set zero` on the third) beside it, and under the card the date and time of the last calibration done here (kept per IMU serial number in `axddata/imu_calibrations.json`). *Calibrated* also shows when the IMU already holds a non-identity reference frame or a non-zero gyro bias. While one calibration runs the other Calibrate buttons wait and its own button reads `Cancel`. Take the robot IMU off the robot to calibrate it: the accelerometer calibration turns it onto its six sides, the others hold it still.

- **Gyroscope**: the live view stays as it is; a bar and *Keep the robot IMU still* appear in the card. Five seconds still (a move starts the timer over) and the bias is stored in the IMU by itself; the bar goes away and the date stays.
- **Accelerometer**: six sides, held in any order. **On a real IMU** the sides are the robot's, as the IMU reports them through its stored orientation (the ORIENTATION drop-downs): **Nose up = the reported +X end up**, Nose down = +X down, **Left side = +Y up**, Right side = +Y down, Lying flat / On its back = top up / down - the model proven on the bench with the VN-100 (0.8.64), kept as it is; only a zero's tilt and heading, or an earlier fit's small correction, is taken out first, so a Set zero never puts the sides off, and a quarter turn in the drop-downs is kept and refined (set it first; the calibration cannot find it). **On the simulated IMU** the sides are the sensor's own shape, read in its own axes whatever it stores: Nose up = the chamfered +Y end up, Left side = the +X flank down, so the simulator's placements match the box as the live view draws it. The two models are kept apart in the code (`BODY_SIDES` / `SENSOR_SIDES` in `src/sensors.py`), so neither can put the other off. The live view becomes the calibration view: the IMU drawn large, as it lies, with the side it is on named under it, and to the right the six positions - *Lying flat, Nose up, Left side, Right side, Nose down, On its back* - each with its picture, name and state: **Suggested** (outlined blue), **Waiting**, **Hold still** (outlined yellow, the circle filling as it is held) and **Done** (green, a filled circle). Above the live view six outlined bars, one per position, fill solid green as each is done (yellow while it is being held). The page detects the side (gravity within 20 degrees of it), captures it after two seconds held still, and when all six are in it fits the mounting and stores the corrected orientation in the IMU by itself. A poor fit (residual over 1 m/s²) is reported and Calibrate starts it again. A VN-100 on USB checks that the frame written to it is a rotation: the page writes the nearest exact one; if the sensor still refuses it (*error 7*) the action box turns red with the values sent, the view closes and Calibrate is offered again.
- **Heading** (a VN-100 on USB only): the **No magnet** box, off by default. Motors and steel pull the magnetometer and the yaw jumps with them; ticked, the magnetometer has no say in the attitude (relative heading, register 35; its tuning at zero, register 36), the yaw comes from the gyro alone and drifts slowly instead; saved in the sensor, and its own values go back when the box is cleared. The box shows what the sensor holds.
- **Zero attitude** (a tare): hold the robot IMU still, in the pose that is to read zero, for 1.5 seconds; a VN-100 on USB is then told to zero itself (`$VNTAR`, saved with `$VNWNV`: the sensor rotates its own reference frame), a board-hosted IMU gets the attitude it read folded into its reference frame and stored, so that pose reads **roll 0, pitch 0, yaw 0** live from then on and every other pose reads relative to it. Roll and pitch are a true calibration (gravity does not move); yaw is zeroed to the heading at that moment - on a VN-100 the heading comes from the magnetometer and gyro, so indoors near motors it can wander. Do the gyroscope and accelerometer first.

**ORIENTATION** (under the cards): three drop-downs, **Roll, Pitch, Yaw**, each 0 / 90 / 180 / 270 degrees, compiled as QGroundControl names it - *Roll 180°, Yaw 90°* (`ROTATION_ROLL_180_YAW_90`), *No rotation* for 0 / 0 / 0; the matrix is yaw after pitch after roll, as PX4 composes it. `Write to IMU` stores it as the IMU's reference frame; `Read from IMU` shows what the IMU holds and sets the drop-downs to it ("stored in the IMU: Yaw 90°", or "near Yaw 90° (fitted ..., 1.5° off)" after an accelerometer calibration); `Verify` asks the firmware to compare the IMU's copy with the board's. The choice is remembered per IMU serial number (`axddata/imu_calibrations.json`) and comes back on every read and every new session; with motors selected, **Save System Config** on the card writes it (and the No magnet choice) into the system configuration's `imus` entry as well, with the saved note beside the button as on the Motors page, and loading that configuration - by Browse or a test's `system` step - sets the drop-downs from it (the file wins over the record). Set this before the accelerometer calibration: on a real IMU the sides are read through it and the result is this orientation refined by the measurement; on the simulated IMU the sides are read in the sensor's own axes and this orientation is written on top of the fit.

**The live view** (right): the IMU as a block, drawn to match its side model. **A real IMU** is the block as it is held on the bench: long in X, nearly as wide in Y, the nose - the chamfered edge - at **+X**, so *Nose up* lifts the chamfer and *Left side* stands the long side up, as the sides are detected. **The simulated IMU** is long along +Y with the +Y end chamfered to its nose (its sides are the sensor's own, nose = +Y) - with its +X, +Y and +Z arrows (+X forward, +Y right, +Z down), drawn as a drafting (oblique) view so that at zero attitude +X is exactly horizontal to the right, +Z exactly vertical down and +Y comes out of the screen toward you as a short slant - no turn is visible until the sensor turns, turning as the sensor turns; the **PITCH, ROLL and YAW** tiles under it (yaw, not a compass heading), the acceleration and rate, and the **action box**: what was last done to the IMU (write, read, verify, a calibration's store) and the time, **dark green when it succeeded, red when it failed** (a firmware that gave no confirmation, a reference-frame disagreement on Verify, a port that did not answer). The data box at the bottom holds the matrices of the last action.

**With the simulator** a simulated VN100 (serial 100426) is on the page the moment it opens, no robot selected; the simulated rotary's board IMU joins as a second tab once the motors are selected. Each is a bench to calibrate: the standalone one is a plain sensor, nothing stored (*No rotation*, the drop-downs at 0 / 0 / 0), with a 1.5 degree roll error between its axes and the body and a gyro bias; the board's one is mounted yawed 90 with nothing stored. Press Calibrate on the accelerometer: the simulator puts the sensor itself on its six sides, by its shape, so each position matches the box as the live view shows it (six buttons under the live view do the same by hand, and roll, pitch and yaw sliders turn it; these controls show only on a simulated IMU's tab); then the gyroscope; the 1.5 degree mounting error still shows at rest, as it would on a robot; Set zero takes it, and any pose the sliders set reads 0 / 0 / 0 from then on. A real sensor on USB is left alone with `--sim` (Connect opens it by hand).

Every command and every sample loop runs off the display thread; nothing here opens a window. A VN-100 on USB is calibrated through its own registers (26 reference frame, 84 gyro compensation), saved to its non-volatile memory; a reference-frame write resets the sensor (a second of silence) so it takes effect. A VN-100 reports the specific force (-g on z at rest) where the simulator reports gravity; the page tells the two apart from the attitude the sensor reports and allows for it. The IMU signals are the **Sensors** group of the Monitor's picker and of AxonFleet's analysis.

## Battery

The bus voltage each actuator reports is checked while it moves. Set the lowest voltage a move may run at: a move fails when the bus sags below it, which catches supply droop and a bench supply that has gone into current limit. **LIM_MIN_BUS_V** is the setting; 0 turns the check off. Planned: the supply itself (nominal voltage, current limit, a warning level) and a live voltage and current readout.

## Collision

Today a joint is kept off its stops by the position window around where it was enabled and by the spring clamp, and Find Home finds a stop by stall detection with a limited push. **LIM_POS_WINDOW**, **LIM_MAX_SPRING** and **HOME_SEARCH_FORCE** are those settings. Planned: contact detection during moves, and limits between neighbouring joints.

## Failsafes

**Failsafes opens the Limits page**, because the limits are what keep a motor safe. They are AxonDrive's ceilings, enforced in the master every cycle, one set per motor (the tab showing is the motor the values belong to): the highest velocity, feed-forward effort, Kp, Kd, the position window around where the motor was enabled, the motor current, the spring force (Kp times the position error) and the lowest bus voltage. The specification column shows the part's own numbers; **Apply limits** refuses values above them. The page also holds the **travel override** (for a unit whose real stroke differs from its part number), the coupling **skew limit**, and **Save System Config**.

At the foot of the page is the **failsafe timing**, fixed in the code and shown so it can be read: the **deadman** (the motor is brought to a quick stop if the application does not refresh it), the **link-lost limit** (how many bad cycles in a row mean the link is lost; the master then stops the motor and the top bar says so) and the **enable timeout**. The same three values are listed under Parameters, group Safety. Planned: a choice of action for each failure, saved with the system configuration, and editable timing.

## Failure Injection

Making a failure happen on purpose to watch the failsafes work: drop the link, fault a drive, make a drive stop answering, lose a sensor. It will work in the simulator only. Coming soon.

## Drive Modes

QGroundControl has Flight Modes; AxonDrive has **drive modes**, the control modes of the actuator. The saved **Kp** and **Kd** of mode 5 (actuator impedance) are the starting gains that every hold, Find Home and move uses (**GAIN_KP**, **GAIN_KD**). The gains of the other modes (7 joint impedance, 8 joint position, 11 cascade position) are kept per motor and edited on the Move tab of Motors. Planned: one table of the modes each actuator generation offers, and a choice of mode per move or test step.

## Joystick

Jogging a joint with a gamepad or joystick, as QGroundControl's Joystick page does for a vehicle: detect and calibrate it, map its axes to joints with a dead man button, set the jog speed. Coming soon.

## Radio

Remote control inputs. What this page is for in AxonDrive is still to be decided; QGroundControl uses its page to calibrate a radio. Coming soon.

## Return & Dock

How a joint finds its home and returns to it. Find Home runs the joint to both stops by stall detection and records the center; Go Home returns to the center. The page holds the six settings: **HOME_FAST**, **HOME_SLOW**, **HOME_SLOW_ZONE**, **HOME_CENTER**, **HOME_FF** (the feed-forward that holds the load) and **HOME_SEARCH_FORCE**. The buttons that run Find Home and Go Home are on the Move tab of Motors. Planned: a dock position, separate from the center.

## Parameters

Every configuration parameter in one table, with its group, default, value and saved value. See [AxonDrive Parameter Manager](AxonDrive_Parameter_Manager.md).

Changes are easy to see. Above the table a line counts **Unsaved** (differs from the saved file), **Changed from default** and the changes made; the **Parameters** item in the sidebar carries the number of unsaved changes, so you can see it from any page; **Changes ...** lists every change - who, when, which motor and parameter, from what to what, and how (the screen, a reset, an import or a revert) - and the list is also kept in `changelog/param_changes.jsonl`. Before **Apply** or **Load file ...** replaces the motors' parameters with a file's, a window lists the values that would change.

## Firmware

The firmware on each actuator. Coming soon: show each Axon's firmware and hardware version, read from the drive, and update the firmware from a file.

## Test and Monitor

**Test** runs, builds and edits tests (user mode shows the same page without the editing buttons); the editor's **Pass / fail criteria** panel sets bounds on the IMU analysis made when the test ends (the g-force table, the attitude, the step response over the step moves: see the Test Writers Manual, 4.5), each judged as a result row of its own; every run with an IMU view recording leaves its IMU samples in `imu_data/<date_time>-<test>.ulg` (ULog, for QGroundControl / Flight Review / PlotJuggler) and `.csv`; **Monitor** plots the motors' signals live. Both have a **Search** box: on Test it filters the list of tests, and in Monitor's *Signals to plot* panel it filters the signals (the ticks of hidden signals are kept). They are also on the launch menu: **Test** opens user mode and **Analyze** opens the Monitor page.

### The IMU view of the Analyze window

The Monitor page (the launch menu's **Analyze**) has a **Show: Motors / IMU** switch at the top. **IMU** records one IMU - picked from those the Sensors page knows: a board's, a VN-100 on USB, the simulated one (`Rescan` asks the Sensors page again) - the moment the view is shown, and plots its channels on the same strip chart, ticked on the left by group:

- **Attitude, zero corrected**: pitch, roll and yaw as the IMU reports them, through the reference frame it stores (the accelerometer calibration and the zero attitude).
- **Attitude, calibrated, not zeroed**: the reported attitude with the zero taken back out - when the frame the accelerometer calibration wrote is on record (the Sensors page records it from 0.8.69 on); otherwise it equals the raw one.
- **Attitude, raw**: in the sensor's own axes, nothing stored applied.
- **Angular velocity** (the rate as read) and **angular acceleration** (the rate's slope over the last five samples), as two groups, the velocity above; then the **acceleration** as read (linear, gravity included).
- **G force, gravity included**: the accelerometer's reading in g, per axis and the vector (1 g on z at rest, with the sign the sensor uses: a VN-100 on USB reports the specific force, -1 g on z).
- **G force, gravity removed**: the linear part, per axis and the vector - 0 at rest, the shaker table's figure.
- **Linear acceleration, velocity estimate and position estimate** in the world frame (x forward, y right, z down): a strapdown dead reckoning from the reported attitude - the accelerometer's gravity taken out, integrated once and twice. While the IMU is **still** (rate under 2 deg/s and the linear acceleration steady for 0.3 s) the velocity is held at zero and the bias follows the reading, so a stationary IMU does not wander; the status line reads *still* or *moving*. Three modes: **arm (attitude x lever)** for an IMU riding on a joint - the position is the lever from the joint (x / y / z in mm, under the 3-D track) turned by the reported attitude, from where it was at Reset, which repeats move for move where the accelerometer cannot resolve a slow swing at all; **shaker (vibration)**, the default - the velocity and position leak back toward zero with a 0.3 s time constant, so a vibration above about 2 Hz shows at its amplitude (5 Hz: 99 %) about the origin and a drift dies away - and **free (dead reckoning)**, plain integration, which drifts as any such estimate does. Press **Reset track and statistics** with the IMU still (the bias is measured over the next half second) right before a run.

The **3-D track** beside the chart (switch it off with its box) draws the position estimate as a path in the same drafting projection as the Sensors page's box, auto-scaled, the newest point marked. Under it, **Keep previous tracks** (off by default): ticked, a Reset keeps the track drawn so far, dimmer, behind the new one (up to twelve); clear, a Reset drops them. **Clear tracks** drops every track at once. Drag the sash between the chart and the track to give the track more room. The `imu_track_clear` test step does the same from a test, and starts the statistics over. Under the chart, while a g-force channel is ticked, the **g-force table** for the shaker table: **X, Y, Z and the vector**, **instantaneous / minimum / maximum / average**, gravity included and gravity removed, since the last Reset. Presets: Attitude, G force, G linear, Velocity, Track. Stop plot / Run plot, the X window, Zoom and the scrollbar work as for the motors; **Stop recording** pauses the sampling; **Save CSV ...** writes every channel of the two minutes kept (`monitor_data/axondrive_imu_<date>.csv`, t_s first, each column headed `name [unit]`). **Units follow the Settings page** (Angle unit deg / rad, Length unit mm / in; the window's Units button toggles the angle unit): angles, angular velocities and accelerations in deg or rad, the velocity and position estimates in mm or in; accelerations stay in m/s² and the g forces in g. The IMU is sampled at up to 100 Hz (a VN-100 on USB at its stream rate; a repeated sample is not recorded twice), 120 s kept. In the user-mode Monitor window an **IMU ...** button opens the same view in its own window.

