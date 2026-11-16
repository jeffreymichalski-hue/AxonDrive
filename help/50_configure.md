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

The IMUs the selected boards publish, one line each: host, kind (VectorNav VN100 on a UART; the SPI IMUs join when their board fields are known), status (streaming, no data, reference-frame faults, packets dropped), output configuration, packet counts, serial number and firmware. Below, as QGroundControl lays it out:

- **Calibration** badges: Orientation (the mounting rotation the IMU stores; red when missing, invalid or unknown, orange on a mismatch with the board's copy), Gyroscope, Level horizon (green when the attitude reads within a degree of level).
- **Mount orientation**: the standard rotations (ROTATION_NONE, ROTATION_YAW_90, ROTATION_ROLL_180 ...), written to the IMU as its reference-frame matrix with **Apply**.
- **Calibrate orientation (6 sides)**: place the robot level, upside down, nose up, nose down, on its left and on its right, pressing Capture each time and holding still two seconds; the best-fit rotation is shown with its residual, then **Write to IMU**.
- **Calibrate gyroscope**: leave the robot still five seconds; the bias is shown, then written.
- **Level horizon**: a small trim so the current pose reads level, folded into the reference frame.
- **Read from IMU** shows what the IMU holds; **Verify** asks the firmware to compare it with the board's copy (the mismatch and missing faults clear when they agree).
- **Live**: acceleration, rate, quaternion, roll/pitch/yaw, a horizon; the right pane draws the attitude as a turning axes triad, and during a calibration what that calibration sees: the body sphere with the gravity arrow and the captured sides (orientation), the X/Y/Z rate traces with the bias lines (gyroscope), a bubble level with 1, 3 and 5 degree rings (level horizon).
- **A VN-100 on USB**: plug its adapter in (it appears as /dev/ttyUSB0 or /dev/ttyACM0), pick the port in the **USB / serial IMU** row, keep 115200 baud unless the sensor was changed, press **Connect**. The sensor's model, serial and firmware are read and it joins the list; if the live values stay at "no data", **Start stream** sets the sensor's async output to VNYMR at 40 Hz. The calibrations then work on the sensor's own registers (26 reference frame, 84 gyro compensation), saved to its non-volatile memory; a reference-frame write resets the sensor, which takes about two seconds.
- **A VN-100 on USB**: the first time the page is shown it scans the USB serial ports (`/dev/ttyUSB*`, `/dev/ttyACM*`) at every rate and connects to the sensor that answers (a sensor from a robot runs at 460800, a fresh one at 115200); **Auto connect** repeats that, **Connect** opens the port and baud typed in the row (`auto` for the baud finds the rate). The sensor joins the list as "VN-100 on ttyUSB0"; its stream is set to the rate in the row (20 to 200 Hz) and the PACKETS column shows the lines per second actually arriving. The page then talks the sensor's own protocol: live values from its VNYMR stream (Start stream sets it to 40 Hz if the sensor is silent), the reference frame from register 26, the gyro compensation from register 84; a write goes to the sensor's non-volatile memory, and a reference-frame write resets the sensor (a second of silence) so it takes effect. A permission error on the port means your user is not in the `dialout` group (`sudo usermod -aG dialout $USER`, then log out and in). `python tools/imu_probe.py --serial /dev/ttyUSB0` checks a sensor from the terminal.
- **With the simulator** the IMU is a bench to calibrate: it is really mounted yawed 90 degrees with a 1.5 degree roll error and its gyro has a bias, so uncalibrated it reads a 90 degree yaw and a 1.5 degree roll at rest. Six buttons place the simulated body (Level, Upside down, Nose up, Nose down, Left side, Right side) for the six-side wizard; after Write to IMU the attitude reads right, the gyro capture shows the bias and the level trim takes out what is left. Two sliders tilt the body freely.

Every command runs off the display thread and the wizards are panels in the page, not windows. The IMU signals are the **Sensors** group of the Monitor's picker and of AxonFleet's analysis.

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

**Test** runs, builds and edits tests (user mode shows the same page without the editing buttons); **Monitor** plots the motors' signals live. Both have a **Search** box: on Test it filters the list of tests, and in Monitor's *Signals to plot* panel it filters the signals (the ticks of hidden signals are kept). They are also on the launch menu: **Test** opens user mode and **Analyze** opens the Monitor page.
