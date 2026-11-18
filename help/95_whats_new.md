# What's New in 0.8 and How to Test It

*Release notes for the 0.8 series and a checklist for trying the current version. Tick each line as you go; anything that does not behave as written is a finding - note what you did and what you saw.*

## 1. What changed in 0.8

| Version | What changed |
|---|---|
| 0.8.0 | the 0.8 design document and the control-station prototype |
| 0.8.1 | the **launch screen**: Apollo picture, QGroundControl-style menu, a live status panel with an E-STOP button; the version in the menu footer |
| 0.8.2 | fix: the Home button on the launch screen |
| 0.8.3 | the application opens in a **window inside the frame** that moves and resizes; a **dark theme** for the Configure and Test screens |
| 0.8.4 | the launch screen says why it could not start instead of guessing |
| 0.8.5 | the window opens at three quarters of the frame, centered; **square and house icons** for Fit and Home; the **Connected / Disconnected banner** at the top right; the cycle, WKC and position readouts moved onto the banner; the **parameter manager** (page 8 Parameters) |
| 0.8.6 | this **help**, with contents, topics and search, opened by the menu's Help item and by F1; the guides brought up to date and given PDF versions |
| 0.8.7 | the **Robots** page: the five robot types as cards, and the system configurations that go with each, in the style of QGroundControl's Airframe setup |
| 0.8.8 | the **Configure sidebar**, in the style of QGroundControl's Vehicle Configuration: a searchable list of setup areas (Overview, Robots, Battery, Collision, Failsafes, Failure Injection, Drive Modes, Joystick, Motors, Ports, Radio, Return & Dock, Sensors, Parameters, Firmware, Test, Monitor); the old numbered pages became Ports, the tabs of Motors, Test and Monitor; the launch menu's **Analyze** opens the Monitor page |
| 0.8.9 | a **Search** box on the Test page (filters the list of tests) and in the Monitor page's *Signals to plot* panel (filters the signals); the test plan below is split into the simulator first, then the bench |
| 0.8.10 | the launch screen's **status panel is small** and sits in a strip of its own under the Apollo picture, so it no longer covers the robots; the window **opens nearly screen-size** |
| 0.8.11 | **Connect** and **Select** are sidebar items under Robots; **Failsafes** opens the Limits page (with the failsafe timing at its foot); Motors has the tabs Enable and Move; the Connect page has a **vertical scrollbar** |
| 0.8.12 | the **E-STOP and the cycle counts stay visible** at the bottom right of the launch frame while the Configure, Test, Analyze or Help window is open; the windows stop above their strip |
| 0.8.13 | the sidebar order changes: **Connection** (the old Ports / Connect page) is above Robots, then Select, **Motors** and **Sensors**, then the rest |
| 0.8.14 | every window has the same top: the **banner** (logo, **AxonDrive Configure / Test / Analyze / Help / Simulator**, the running figure) with the **E-STOP state and button** under it; the old "Test Suite" title is gone; the Help and Simulator windows gained the banner and the E-STOP |
| 0.8.15 | the simulator's three buses are listed **linear, linear (1.7), rotary** so the motors come out ML_001, ML_002, MR_003 and `arm.json` / `arm_rcm.json` load; the Configure, Test, Analyze and Help windows can again be **resized** and moved anywhere in the frame (only the default size and Fit keep above the status panel) |
| 0.8.16 | fix: the **Simulator view** window (and the Help window) failed to open with a Tk error, because the new banner header overwrote a name Tk keeps for each widget; the tests now check for that |
| 0.8.17 | the **Robots page** is one flow - choose the robot, choose its system configuration, Apply - and Apply now loads the configuration **and selects the motors** (the Select page's work); the robot cards use **photos** (A2, A2.5, A3, the Torso Arm cleaned on white, an A3 Wheelbase mock-up) with the type label drawn on them |
| 0.8.18 | the top bar has the connection **state** (plain coloured text with a dot) and a **Connect / Disconnect button** (solid, raised, green or slate) that changes it; Disconnect brings the motors to rest and closes the buses |
| 0.8.19 | after a connect the **Robots page opens by itself** and identifies the robot from the motors found; when exactly one saved configuration fits it is loaded and the motors are selected with no further step; the **motor names and the system configuration controls moved from Connection to Robots**; **Browse ...** and **Browse ...** load any system configuration file; the top bar's state and button are documented with a picture |
| 0.8.20 | **Configure opens on the Robots page**; the **simulator window draws every simulated motor** (two linear and one rotary for the arm), not just the active one; a test's own **system step** no longer jumps to the Robots page and, with no configuration named, identifies the robot from the motors found |
| 0.8.21 | **Settings** window (default mode, units, color theme) - they are settings, not parameters, so the Application group is gone from the Parameter Manager; a real **light theme** (palette, launch screen, banner); **changed parameters are visible**: summary line, sidebar badge, Changes window and journal file, and a diff before a configuration is loaded |
| 0.8.22 | **AxonFleet link** (`fleetlink.py`): AxonDrive announces itself on the LAN, answers the fleet's Scan and Import, receives configurations the fleet pushes (into systems/, nothing loads by itself) and reports live activity every 5 s; switched off with `AXONDRIVE_NO_FLEET=1`; the simulator announces as sim-<hostname> |
| 0.8.23 | the fleet link also sends every **Status Log** line (the fleet keeps a searchable log of every session) and, when a test ends, its **report and the Monitor's recording** of every motor (50 Hz) to the fleet's test repository |
| 0.8.24 | **Session recording and analysis**: every motor is recorded for the whole of a test (`reports/<test>_monitor_<motor>.csv`, 400 Hz, however long the test) and analyzed when it ends (`<test>_analysis.json`: per-signal statistics and the tracking error); recording, analysis and files go to the fleet. **Monitor's signal picker rebuilt**: plain names with units, grouped Motion / Electrical / Control / Status with subgroups, presets, rotary-only signals hidden for a linear drive and the other way round; hover a name for the raw field |
| 0.8.25 | the fleet link logs a failed report once ("cannot report to ...; check fleet_url in fleet.json") |
| 0.8.26 | tests carry a **version** field (`"version": "1.2"` in the test file, written to the report; AxonFleet shows it beside each result, or the AxonDrive version when a test has none) |
| 0.8.27 | Monitor's signal picker regrouped: **Physical, Mechanical, Electrical, Temperature, Command, Encoders / Feedback, Status** with subgroups; a **raw field names** switch; presets per category. `tools/export_signal_rules.py` hands the same catalog to AxonFleet |
| 0.8.28 | a test saved without a description gets a one-line default (name, step count, step kinds, DUT), editable in the test editor; the shipped tests' descriptions shortened to one line |
| 0.8.29 | Robots page rearranged: the motor names and system configuration box sits in the right column above Apply; the **EtherCAT node table** (tick, name, couple, Select and Read Node Information, the motor PDO tabs) is at the foot of the Robots page; the Select sidebar item just points there |
| 0.8.30 | sidebar: **Select removed** (its table is on the Robots page), **Motors** (enable, faults, gains) and **Moves** (define and run moves, home) are separate items, a new **Joint** page lists the coupled groups and single motors of the configuration; the sidebar list **scrolls** when the window is too short |
| 0.8.31 | **fix: a test run from a cold window froze the application** at its first enable step: the engine's thread read the Move page's coupling switch through Tk, which deadlocks; it reads a plain copy now, and a stand-in test guards the engine's paths against Tk reads |
| 0.8.32 | **fix: the application stalled during a test once the Monitor history was full**: the session recorder copied the whole 120 s history every second under the master's lock; it now takes only the new samples (a few ms) |
| 0.8.33 | `AXONDRIVE_TRACE=1 python run_axondrive.py --sim` prints every test step's start and end, the system step's stages, the runner's enable, the recorder's passes and a GUI heartbeat to the terminal, to find a stall without a debugger |
| 0.8.34 | the trace prints the GUI heartbeat before the drawing calls and the traceback of a display error once; the session recorder waits for the test's motors to be running before it starts (a test run from cold started it with none) |
| 0.8.35 | a **watchdog** restarts the window's refresh when it stops (seen after a test's system step on a cold start) and logs it; the trace says when |
| 0.8.36 | with `AXONDRIVE_TRACE=1` a plain watcher thread prints the display thread's own stack to the terminal when its heartbeat stops for 5 s ("MAIN THREAD STALLED"), so a stuck window says where it is stuck |
| 0.8.37 | **fix: a test run from a cold window froze the display.** The engine's system step called Tk from its own thread (`after`), which wedged Tcl's event loop; worker threads now hand work to the Tk thread through `ui_call`, and a test forbids any direct Tk call from a worker (the Move page workers, the Monitor save and the fleet push used the same pattern and are moved too) |
| 0.8.38 | every connect (Connect button, Rescan, a test's system step) writes "connect: opening the buses" to the Status Log, and the trace names the caller, to find a connect loop |
| 0.8.39 | **fix: the display froze during a test run from a cold window** (bisected to 0.8.32): the session recorder read the motors' history ring while the cycle thread wrote it; the master now hands each sample to the recorder through its own queue (a tap), with no lock and no shared iteration |
| 0.8.40 | the recorder's tap carries the same row as the history (the `cmd:` columns too; 0.8.39 raised KeyError every pass); the fleet link's HTTP server no longer does a reverse DNS lookup on start (it blocked the window for seconds); `tools/stack.sh` prints the display thread's native backtrace with gdb |
| 0.8.41 | the session recorder is 0.8.31's again (copy the ring under the lock, write the new tail): the two cheaper drains of 0.8.32 and 0.8.39 both froze the window on a test run from cold, 0.8.31's never did; a test pins it |
| 0.8.42 | **fix: the window froze when a test was run from cold with the simulator**: the connect destroyed and recreated the simulator window, and mapping that new window with the engine's threads busy hung Tk (seen with gdb, inside MapFrame of the Tk build in /usr/local). The simulator window is now created once and kept; a connect only redraws it, and nothing on a test's path opens a window. Open it from the Simulator button, before or after a test |
| 0.8.43 | the Progress table redraws a row only when its status or detail changes (it was rewritten every 50 ms for the whole test, keeping Tk and X busy); `run_axondrive.py` calls `XInitThreads()` before Tk opens the display |
| 0.8.44 | the **result screen is drawn inside the application window** (it was a new toplevel; opening one as the test's threads wound down froze the window on the Tk build in /usr/local, as the simulator window did on connect). Same colored PASS/FAIL panel, same buttons |
| 0.8.45 | with `--sim` the simulator window opens at startup and stays: a connect fills it, a disconnect empties it (hint shown), the Simulator button brings it back if closed; it is never created during a connect or a test |
| 0.8.46 | **fix: a test run from cold on the rig stopped in its connect step**: the select step drained Tk's idle queue (`update_idletasks`) to repaint its status line, and on this laptop's Tk that never returned; the two drains on the connect path are removed |
| 0.8.47 | a test's system step reads the drives (object dictionary, PDO layout, reaching OP: seconds per drive on real hardware) on a worker thread; the window keeps painting and shows "reading 2 of 3: ML_001 on enx..." meanwhile. The Select button and the Robots page's Apply read as before |
| 0.8.48 | the trace's stall watcher stays quiet during a normal close (the window waits for the motors' soft release on purpose); a crash or an abnormal exit still reports |
| 0.8.49 | **Sensors page, first pass for the VN100 IMU**: the IMUs on the selected boards (found by their `imu__` fields), live acceleration, rate, quaternion and roll/pitch/yaw with a horizon, health and reference-frame faults; QGroundControl-style calibration: mount orientation (ROTATION_*), six-side orientation fit, hold-still gyro bias, level horizon; Read / Verify of what the IMU stores. The simulated rotary carries a VN100 with a tilt control. IMU signals are a **Sensors** category in Monitor, the recording and AxonFleet |
| 0.8.50 | Robots page: step 3 folded into step 2. Under the configurations: **Assign file ...**, **Unassign selected**, **Discard**, **Apply**; the former Load file / Select motors / Save current as new buttons are gone (Load, Browse ... and Save as ... in the names box, and the *Also select the motors* tick with Apply, do the same). The Sensors page rescans by itself when the selected motors change |
| 0.8.51 | Robots page, step 2 only: under the configurations **Assign file ...** (any file; one from outside systems/ is copied in and marked for the robot: the former Browse ...), **Unassign selected**, **Discard**, **Apply**, then **Save** and **Save as ...**; the names box holds only the motor name entries, taken when you save (no Apply names, Config drop-down or Load) |
| 0.8.52 | **fix: a Rescan or a second Connect dropped the loaded system configuration** to discovery defaults without a word (names, coupled groups, limits gone; the node table showed `[ - ]` for coupled motors while the Robots page still called the file Current). The file is loaded again when the same motors are found; the log says "rescan: arm_rcm.json kept". The COUPLED cell has one format |
| 0.8.53 | **Sensors: the calibrations draw**. Orientation: a turning body sphere with the axes, the live gravity arrow and every captured side as a colored point; Gyroscope: X/Y/Z rate traces while holding still, then the bias lines; Level horizon: a bubble level (1/3/5 deg rings), the bubble centered once the trim is written; idle: the live attitude as a turning axes triad. **The simulated IMU is a bench to calibrate**: it is really mounted yawed 90 deg with a 1.5 deg roll error and its gyro has a bias, so uncalibrated it reads wrong; six placement buttons (Level, Upside down, Nose up, Nose down, Left side, Right side) place the simulated body for the six-side wizard, and after Write to IMU the attitude reads right |
| 0.8.54 | **the simulator window draws the IMU** under the motors: a horizon with the attitude, acceleration and rate bars, the quaternion and health, from the same simulated IMU the Sensors page reads, so the placements and the sliders show in both. fix: the IMU's parameters can be written while a drive is enabled (the Sensors page's writes were refused by the gains-and-limits guard); the calibration wizards' buttons sit right under the drawing (they were pushed off the pane) |
| 0.8.55 | **a VN-100 on USB**: the Sensors page has a USB / serial IMU row (port, baud, Connect, Disconnect, Start stream); the sensor's own ASCII protocol (`src/vn100_serial.py`: VNYMR stream, registers 26 reference frame, 84 gyro compensation, 1/3/4 identity, $VNWNV, $VNRST) behind the same page interface as the board-hosted IMU, so every calibration works on it. the page **finds the sensor by itself** the first time it is shown (every USB port, every rate; **Auto connect** repeats it) and starts the stream at the chosen rate (20 to 200 Hz, 40 default; the PACKETS column shows the measured lines per second). `tools/imu_probe.py --serial /dev/ttyUSB0 auto` checks a sensor from the terminal. pyserial added to requirements (a termios fallback works without it on Linux) |
| 0.8.56 | **fix: a linear motor's recording was analyzed as rotary** (a PB320 publishes the same field names as a rotary; its kind now comes from the system configuration), so AxonFleet's Analysis showed ML_001 and ML_002 as rotary with radians. The analysis file states the drive kind; AxonFleet 0.8.2 reads it and shows meters and newtons for a linear motor |
| 0.8.57 | `AXONDRIVE_TRACE=1` also counts `<Configure>` events per widget and prints the busiest five in each tick line: a layout that never settles (the display thread then spends its time in Tk's geometry managers and clicks starve) shows as one widget with thousands of events |
| 0.8.58 | the TRACE configure-event line names each busy widget's class and text |
| 0.8.59 | **fix: AxonDrive stopped answering clicks after a test on the rig** (the PASS/FAIL panel's buttons did nothing). The Robots page's two panels sat in a grid whose size followed their content while their content was laid out from the grid's width; from the select on, the page re-laid itself out about 400 times a second and the display thread starved. The grid now keeps a height of its own, set after each redraw. The result panel is modal: it must be acknowledged (Close, Show Report, Test Next DUT) before anything else is clicked |
| 0.8.60 | a window opens **filling the frame above the status strip** (up and to the left), so the Test page's Progress list and the status panel's E-STOP are in view from the start; the Fit button and a double-click on the title bar toggle to the centered three-quarter size and back. The Status Log starts **collapsed to one slim row** (Show log); its Copy / Save / Clear / Expand buttons appear with the log |
| 0.8.61 | **fix: picking signals in the Monitor during a test faulted the drives** (DRIVER / DRV) and dropped the arm. The chart and the session recorder copied the whole two-minute history under the master's lock, which the cycle thread needs for every exchange; they now copy only the samples they need (`history_tail`), microseconds, never a missed deadline. **Monitor in its own window**: in the Test window, Monitor opens "AxonDrive Monitor" (motor, signal picker with presets, window length, strip chart on its own timer), independent of the running test and of the result panel; in Configure the Monitor page is unchanged. The result panel stays modal through a click-blocker in the application window instead of a Tk grab, so the Monitor window keeps working |
| 0.8.63 | **the Sensors page is QGroundControl's IMU screen**. **One tab per IMU** (as the Move page's motor tabs) under the USB row, with the IMU's status, serial and firmware under the tabs. Left, the sensor cards **GYROSCOPE / ACCELEROMETER / ZERO ATTITUDE**: a circle filled green when calibrated (empty otherwise, *Calibrated* / *Uncalibrated* under it), `Calibrate` beside it, the date and time of the last calibration under the card (kept per IMU serial in `axddata/imu_calibrations.json`); under them **ORIENTATION** from three drop-downs (roll, pitch, yaw in 0 / 90 / 180 / 270 degree steps) compiled into QGroundControl's name (`ROTATION_ROLL_180_YAW_90`, "Roll 180°, Yaw 90°"; what the IMU stores reads back into them) with Write / Read / Verify. Right, the **live view**: the robot IMU as a box (its +X end chamfered to a nose) with +X, +Y, +Z arrows turning with the sensor - seen from the front-right and a little above, so at zero attitude +X points right, +Y comes out of the screen and +Z points down - PITCH / ROLL / YAW tiles (yaw, no compass), and an **action box** that says what was last done to the IMU, dark green when it worked and red when it failed. The **gyroscope** calibration and **Set zero** run in their card (a bar, *Keep the robot IMU still* / *Hold the robot IMU still in the pose that is to read zero*, Cancel) and store their result by themselves - Zero attitude is a tare: the pose held becomes the zero and reads pitch 0, roll 0, yaw 0 live from then on (a VN-100 on USB does it with its own `$VNTAR`; a board-hosted IMU gets the attitude folded into its reference frame); the **accelerometer** one turns the live view into the six positions (Lying flat, Nose up, Left side, Right side, Nose down, On its back: picture, name, Suggested / Waiting / Hold still / Done with a circle that fills green) with **six outlined bars** above it that fill solid green as each side is done; sides are detected in any order, held two seconds, and the fit corrects and stores the mounting. Top row: `Rescan` (boards and USB ports), the USB port / baud / rate fields, Connect, Disconnect, Set rate. **With `--sim` a simulated VN100 is there the moment the page opens** (serial 100426, no robot selected; the simulated rotary's board IMU joins as a second tab once the motors are selected), a real sensor on USB is left alone, and the accelerometer calibration turns the simulated IMU through its six sides by itself. **A window opens with the full height of the frame, left of the status panel** (0.8.60 took the full width above the panel's strip, which gave up the height; the panel's column at the right is now what stays clear, so the E-STOP is never covered and the page has its height). **Menu: Close and Help swap places** (Settings and Close on one row, Help under them) |
| 0.8.62 | the result panel no longer covers the page (0.8.61's blocker hid the window behind it). It is modal by refusal: while it waits, the sidebar does not change page and the Test page's Run, Refresh, Import and Export do nothing (the panel is raised and the bell rings); E-STOP, the status panel and the Monitor window keep working |
| 0.8.59 | **fix: the window stopped answering clicks after a select on the rig** (the PASS panel's buttons did nothing): the Robots page's two-panel grid followed its panels' content while the panels were laid out from the grid's width, and from the select on the page re-laid itself out about 400 times a second (TRACE's configure counter named it). The grid keeps a height of its own now |
| 0.8.55 | **a VN-100 on USB**: the Sensors page has a USB / serial IMU row (port, baud, Connect, Disconnect, Start stream); the sensor's own ASCII protocol is spoken directly (`src/vn100_serial.py`): the VNYMR stream for attitude, acceleration and rate, register 9 for the quaternion, 26 for the reference frame, 84 for the gyro compensation, 1/3/4 for model, serial and firmware, $VNWNV to save, $VNRST after a reference-frame write. Every calibration of the page works on it. `tools/imu_probe.py` probes an EtherCAT bus for IMU fields. pyserial added to requirements (a termios fallback works without it on Linux) |
| 0.8.50 | Robots page: step 3 folded into step 2. One row under the configuration list holds **Assign file ...**, **Unassign selected**, **Discard** and **Apply**; Load file, Select motors and Save current as new are gone (Browse ..., the *Also select the motors* tick with Apply, and Save as ... do the same) |

## 2. Testing this version

Test in two parts. **Part 1 runs everything in the simulator** (`python run_axondrive.py --sim`), which needs no hardware, so a failure there is a software problem. Only when Part 1 is clean go on to **Part 2, live on the bench** (`python run_axondrive.py`), where the hardware can also be at fault.

## Part 1 - in the simulator

### Start and the launch screen

- [ ] The window title reads AxonDrive 0.8.63 and the menu footer reads v0.8.63.
- [ ] The window opens nearly the size of the screen (about 1830 x 980 on a 1920 x 1080 screen). The Apollo picture fills the frame between the top bar and a strip at the bottom, both robots whole. Resize the main window smaller and larger: the picture follows, the top bar stays, and the panel never covers a robot.
- [ ] The menu is open at start with Work, Test, Analyze, Configure, Settings, Close and Help (0.8.63: Close and Help swapped; Help is the last tile, under Settings). Click the logo: it closes and opens. Press Esc with it open: it closes. Click outside it: it closes.
- [ ] The small panel at the bottom right, in its own strip under the picture, shows "no bus", dashes for the readouts (cycles, wkc miss, cycle, abs, rel, delta), a red E-STOP button and ESTOP ?. With `--sim` the top bar shows an amber Simulator tag.

### The simulator window and the whole simulated run

- [ ] With `--sim`: Connect (top right) and let the Robots page select the three motors. The **simulator window** opens with **three drawings, one per motor**: two linear stages named ML_001 and ML_002 and a rotary named MR_003, each moving with its own motor (enable a motor and move it: only its drawing moves). It has the banner reading AxonDrive Simulator with the E-STOP state and button, and the terminal shows no traceback. Click each motor's tab: no traceback.
- [ ] Enable a motor, open Test, run the simulated test **t_R001** (select it in the list, Run): it runs to a PASS and writes its report, with the Simulator view moving along and no traceback in the terminal.
- [ ] Open Help: the window opens with its banner (AxonDrive Help) and the E-STOP row, with no traceback.

### The simulator order and resizing the windows

- [ ] With `--sim`, tick the simulator box on Connection: the three buses are listed **sim-linear, sim-linear17, sim-rotary** and connect in that order. On Select the motors are named **ML_001, ML_002, MR_003**.
- [ ] At the foot of the Robots page choose `arm_rcm.json` (or `arm.json`) in the System config box and press **Load**: it loads with no message, and the system line reads "3 motor(s): ML_001, ML_002, MR_003". (A file that does not match still gives the message that says what differs.)
- [ ] Drag each **edge** and each **corner** of the Configure window: it resizes, down to the smallest size (960 x 680) and up to the whole frame. Drag the title bar: it moves. Try the same on the Help window. Fit and the double-click on the title bar still work, and a double-click again returns the window to its default size.

### The banner and the E-STOP at the top of every window

- [ ] Open Configure. The top of the window shows the logo (with its version badge) at the left, **AxonDrive Configure** in blue, and the running figure at the right. Under the banner is the row with the AxonDrive version, Mode, Units, the E-STOP state and the red **E-STOP** button. "Test Suite" appears nowhere.
- [ ] Switch Mode to user: the banner reads **AxonDrive Test**. On the launch menu choose **Analyze**: it reads **AxonDrive Analyze**. Back in Configure it reads AxonDrive Configure again.
- [ ] Open **Help** (the menu's Help item or F1). It opens with its contents tree, the search box and a topic, under a banner that reads **AxonDrive Help**, with the E-STOP state and the **E-STOP** button under it. Press it with a motor enabled: the drive turns off, and the state label follows (ESTOP OFF / ASSERTED) as it does elsewhere.
- [ ] With `--sim`, select the motors: the **simulator window** opens (one window, not several) with the drawn actuator, under the banner **AxonDrive Simulator**. Press **Simulator view**: its window has the banner (**AxonDrive Simulator**) and the E-STOP state and button at its top.
- [ ] Resize each window: the banner scales to its width and keeps its proportions. With `--direct` (no launch screen) the banner says Configure in developer mode and Test in user mode.

### The E-STOP and the cycle counts with a window open

- [ ] Open Configure, then Test, then Analyze, then Help (the house icon between them). Each time the small panel stays at the bottom right, drawn over the frame and above the window: the bus state, the cycle counts and the E-STOP button.
- [ ] With a motor selected and a window open, the **cycles** number keeps counting up and wkc miss stays at 0. (On the bench the same numbers are also in the window's own banner.)
- [ ] Click the panel's **E-STOP** with the Configure window open: the drives are disabled and the ESTOP line changes, as it does from the launch page.
- [ ] Press the window's **Fit** icon: the window fills the frame down to the panel's strip and does not cover the panel. Drag the bottom edge down: the window grows to the bottom of the frame and the panel is drawn over its corner, still in view. Make the main window smaller: the panel is still in view.

### Session recording, analysis and the signal picker

- [ ] Monitor, **Signals to plot**: seven boxes (Physical, Mechanical, Electrical, Temperature, Command, Encoders / Feedback, Status) with subgroups; names read "Output position  [rad]", "Motor current (q)  [A]", "Stiffness Kp  [N m/rad]"; hovering a name shows the raw field, and **raw field names** switches the whole panel to them. Press **Physical**: position, commanded position and velocity are ticked and plotted. With a linear motor active the units read m, m/s, N and the encoder (A1339) signals are gone; with a rotary one they are back.
- [ ] Run `t_R001`. The Status Log says "recording 3 motor(s) for the test"; when it ends, "analysis ML_001: ... tracking error: max ... rms ..." for each motor, and `reports/` holds `<test>_monitor_ML_001.csv` (and _002, _003) with the whole test, plus `<test>_analysis.json`.
- [ ] A test longer than two minutes (run `t_R001` twice back to back, or a longer one): the recording covers all of it, not the last 120 s.
- [ ] In the fleet, **Tests**, open the result: an Analysis section per motor (tracking error, then statistics by group), "Files on this machine" links that open the report text and the recordings, and the signal plot with plain names.

### The Sensors page: the IMU screen

- [ ] With `--sim`, open Configure > **Sensors** straight away (nothing selected): one tab, *Simulated VN100 - simulator*, and under it *status OK, serial 100426*. After a select the simulated rotary's own IMU is a second tab, *VectorNav VN100 - EtherCAT, MR_003 (UART)*, serial 100425. Right, the live view: a grey box with a chamfered nose, red +X, green +Y and blue +Z arrows (Z down); the PITCH / ROLL / YAW tiles under it read about 0, +1.5 and +90 (the simulated IMU is really mounted yawed 90 degrees with a 1.5 degree roll error).
- [ ] Left, the three cards read **Uncalibrated** with an empty circle (identity frame, zero bias); the ORIENTATION card shows Roll 0 / Pitch 0 / Yaw 0, **No rotation**, "stored in the IMU: No rotation".
- [ ] The Simulated IMU buttons under the live view (Lying flat, Nose up, Left side, Right side, Nose down, On its back) turn the box; the sliders tilt it.
- [ ] Pick Roll 180 and Yaw 90: the line reads **Roll 180°, Yaw 90°   (ROTATION_ROLL_180_YAW_90)**. Press Calibrate on Accelerometer: nothing starts, the data box says to Write to IMU first. Set Roll back to 0 (Yaw 90) and press **Write to IMU**: the action box turns dark green "✓ Write to IMU: Yaw 90° (ROTATION_YAW_90) stored in the IMU", the Accelerometer circle fills green, the tiles read about 0 / 0 / 0.
- [ ] Press **Verify**: the action box says the reference frame agrees with the board's copy (green). **Read from IMU** reports the stored frame and the gyro bias (green) and sets the drop-downs.
- [ ] **Calibrate** on Accelerometer: six outlined bars above the live view, "Ready to calibrate", and the live view shows the box large on the left with the six positions listed on the right (Lying flat *Suggested* in blue, the rest *Waiting*). The simulator turns the IMU onto each side by itself (the Simulated IMU buttons do the same by hand): the position the body is on turns yellow with *Hold still ... %* and its circle fills over two seconds, its bar above fills yellow, then it reads *Done* in green with a filled circle and a solid green bar. After the sixth the banner says the mounting is 1.50° off the stored orientation, the corrected orientation is stored by itself, the action box turns green ("✓ Accelerometer calibration: ..."), the live view returns, the card reads Calibrated with the date and time under it, and "stored in the IMU: near Yaw 90° (fitted ..., 1.5° off)".
- [ ] **Calibrate** on Gyroscope: the live view does not change; a bar and *Keep the robot IMU still* appear in the card, the button reads Cancel. Move a slider: *It moved - keep the robot IMU still; starting over*. Left alone five seconds: the bias (+0.012 -0.008 +0.004) is stored by itself, the bar goes away, the circle fills green, "Calibrated <date time>" stays under the card, the action box is green.
- [ ] Tilt the body with the sliders (say roll 10, pitch -20) and press **Set zero** on Zero attitude: *Hold the robot IMU still in its zero pose ...*, the bar fills over 1.5 seconds, the zero is stored, the tiles read 0 / 0 / 0 in that tilted pose, the card reads Calibrated with its date and the action box is green. Move the sliders: the tiles read the change from that pose.
- [ ] Cancel in a running card (or the Accelerometer's Cancel) returns the page to normal; the Calibrate buttons come back. With a VN-100 on USB as well as the simulated one there are two tabs; each keeps its own cards and calibration dates.
- [ ] Live, with a VN-100 on USB: the row reads VectorNav VN-100, USB /dev/ttyUSB0 @ 460800, OK with the rate in Hz; the box follows the sensor in your hand. Its accelerometer calibration detects the sides as you turn the sensor (the log notes that it reports the specific force, -g on z at rest, which the page allows for). A write to it resets the sensor for about a second.

### The AxonFleet link

- [ ] Start AxonDrive (`--sim`): the Status Log says "fleet link: announcing as sim-<hostname> on the LAN (UDP 8471), endpoint on port 8472". With AxonFleet's page open on the same network, Robots, **Scan**: the bench is listed as new with its configuration and motor count. **Import new robots**: it appears in the fleet with the configuration as a development version, and AxonDrive's log says "imported into the fleet at ...". A `fleet.json` now sits next to `axondrive_settings.json`.
- [ ] The fleet's Dashboard shows the bench live: cycles moving, enabled drives, E-STOP state, the last test's verdict after you run one.
- [ ] In the fleet, deploy a version to the bench: AxonDrive's log says "the fleet sent arm_rcm.json"; the Robots page's status line says so too; the file is in systems/, and nothing was loaded by itself. Browse ... loads it.
- [ ] Run `t_R001` on the imported bench: the Status Log ends with "fleet link: test result t_R001 PASS sent to the fleet (3 monitor file(s))"; in the fleet, **Tests** lists it newest first, opens to the steps, and plots the recorded signals of each motor. **Logs** shows this session's Status Log lines, searchable.
- [ ] `AXONDRIVE_NO_FLEET=1 python run_axondrive.py --sim`: no announcing, nothing else changes.

### Settings, the light theme and visible changes

- [ ] Launch menu, **Settings**: a window opens with Default mode, Angle unit, Length unit and Color theme, each marked "default". Pick **rad**: the label turns bold with "changed from default (deg)", and an angle on the Move page now reads in radians at once. Pick **deg** again.
- [ ] Pick **Light** under Color theme: the message says it takes effect at the next start and **Restart now to apply the theme** appears. Press it (nothing enabled, no test running): AxonDrive restarts in the light theme. Check the launch menu, the top bar, the Connection state and button, the status panel, a Configure page, the Test page and the Monitor plot for text you cannot read, and tell me where. Go back to Dark the same way. **Reset all to defaults** returns every setting.
- [ ] Parameters: the table no longer has an Application group; choosing "Master safety timing (fixed in the code)" shows three grey rows.
- [ ] **Changes are visible.** Connect in the simulator, let Robots load a configuration, open Parameters and change a limit: the line above the table reads Unsaved: 1, the **Parameters** item in the sidebar shows a 1 (also while you are on another page), the row is amber. **Changes ...** lists it with your user name, the motor, was and now. Save: the badge clears and the row turns green. Reset selected: a second entry, "reset". Quit and start again: **Changes ...** still lists them (they are in `changelog/param_changes.jsonl`).
- [ ] **Apply lists what it changes.** Change a value, then Robots, choose the card, Assign file, Apply: a window lists the values the file would change (motor, parameter, now, in the file) with **Load it** and **Cancel**. Cancel changes nothing.

### Configure on the Robots page, and a test's own setup

- [ ] On the launch menu choose **Configure**: the window opens **on the Robots page**, not on Connection or the page you last used. Choose Test, then Configure again: Robots again.
- [ ] **A test sets itself up.** Press **Disconnect** (or start fresh), open **Test**, select `t_R001` and press Run **without** connecting by hand. Its first steps connect every ticked interface, load the configuration and select the motors, and the next steps enable them: the progress table shows each step PASS in turn, the page does **not** jump to Robots, and the test ends with a PASS and a report. (With a test that names no `config`: if exactly one saved configuration fits the motors found it is loaded; the Status Log says "system step: identified the robot, loaded ...".)
- [ ] Do the same from the Configure window (developer mode): the same result, and the Robots page stays out of the way while the test runs.

### After a connect: identify, load, select

- [ ] Start with `--sim`. Do not open any page. Press **Connect** at the top right. The state turns amber, then green, and the **Robots page opens by itself**. The line under the strip at the top says "Found 3 motors (linear PB320, linear PB320, rotary RB430)."
- [ ] With the shipped `systems/arm.json` and `arm_rcm.json` both present, the line goes on: "2 saved configurations fit them: arm, arm_rcm. Choose one (step 2) and press Apply, or Browse ... to use another." Nothing is loaded and the state stays **Connected - 3 buses**.
- [ ] Choose the Torso Arm card, press **Assign file ...** and pick `arm_rcm.json`, click it in the list and press **Apply**. After you confirm: "arm_rcm.json loaded for the Torso Arm. 3 of 3 motors selected." and the state reads **Connected - 3 motors**.
- [ ] Press **Disconnect**. Rename `systems/arm.json` to `arm.json.bak` (so exactly one file fits). Press **Connect** again: the Robots page opens, the line reads "Identified: Torso Arm - arm_rcm.json.", the file is loaded and the motors are selected **with no further action**. Rename the file back.
- [ ] Press **Browse ...** (names box), pick a file: it asks first, loads it and selects the motors (the tick *Also select the motors* decides the last part). Cancel the dialog: nothing changes. Try a file for a different number of motors: the message says what differs and nothing is selected.
- [ ] At the foot of the Robots page: the motors with a name box each, **Apply names**, the **System config** box with **Load** and **Browse ...**, **Save system config** and **Save as ...**. Change a name, press Apply names and Save system config. The Connection page does **not** have these controls any more and tells you the Robots page opens by itself.
- [ ] **Rescan** on the Connection page stays on that page. With no interface ticked, **Connect** opens the Connection page and says to tick them.
- [ ] Start a test and press **Disconnect**: it asks and says it will stop the test (the result is saved as ABORTED).

### The connection state and its button

- [ ] Top right: the state, **Disconnected** with a red dot, as plain text, and beside it a solid green **Connect** button with a light edge and a shadow. They look different: the words have no box, the button is clearly something to press. The button lightens when the mouse is over it; the words do not react.
- [ ] Press **Connect** (with `--sim` the three simulated buses are ticked by default; live, the wired ports are). The state shows amber **Connecting ...** with a grey **Connecting ...** button that does nothing, then green **Connected - N bus(es)** and a slate **Disconnect** button.
- [ ] On Select (or from Robots) select the motors: **Connected - N motor(s)**.
- [ ] Press **Disconnect**. If a drive is enabled it asks first and **No** leaves everything as it was. After Yes: the motors are brought to rest, the state is **Disconnected** again, the Connection page's tables and the motor tabs are empty and the page says "disconnected". Press **Connect** again: it reconnects.
- [ ] Open the Connection page and untick every interface, close the window (house icon), press **Connect**: the Connection page opens and says to tick the interfaces; nothing connects.
- [ ] Clicking the words **Disconnected / Connected** does nothing. The button works from every window and from the launch screen.
- [ ] Live: unplug a cable with the drives **disabled**: the state turns amber **Link lost** and the button offers **Connect**. Plug it back and press Connect. (Never pull a cable with a drive enabled.)

### The window

- [ ] Configure opens a window at about three quarters of the frame, centered, with the Apollo picture visible around it.
- [ ] Drag the title bar: the window moves and stops at the frame's edges and below the top bar.
- [ ] Drag each edge and each corner: it resizes, stays inside the frame, and stops at its minimum size.
- [ ] Click the **square icon**: the window fills the frame. Click again: three quarters and centered. Double-click the title bar: the same toggle.
- [ ] Resize the main window with the window untouched: it stays centered at three quarters. Move it, then resize the main window: it stays inside.
- [ ] Hover each title-bar icon: its name shows in the title bar.
- [ ] Click the **house icon**: the launch screen returns. Open Configure again: the window is where you left it and the bus is still open.
- [ ] Open the menu while the window is open: the menu appears above the window.

### The banner readouts and the theme

- [ ] Under the title on the banner (bottom left) you see the cycle, wkc miss and cycle time, and the position (abs, rel, delta). They update while a motor is selected; without one they show dashes.
- [ ] The top row has Mode, Units, the bus state, the ESTOP state and the E-STOP button, and no cycle readout.
- [ ] Every page is dark and readable:
- [ ] `AXONDRIVE_THEME=light python run_axondrive.py` brings back the light look.

### The Configure sidebar

- [ ] Choose Configure: a list runs down the left with a search box above it. Each item has an icon; the divider falls between Sensors and Parameters; Parameters, Firmware, Test and Monitor are under it.
- [ ] Click each item in turn: its page opens, the line under the banner changes, and the item is highlighted. Pages that are not built say **Coming soon** and list what is planned.
- [ ] The list reads Overview, **Connection** (directly above Robots), Robots, Select, **Motors**, **Sensors**, Battery, Collision, Failsafes, Failure Injection, Drive Modes, Joystick, Radio, Return & Dock; then the divider and Parameters, Firmware, Test, Monitor. **Failsafes** opens the Limits page (title "Failsafes - the software limits") and highlights Failsafes; at its foot is the failsafe timing (deadman, link lost, enable). Motors opens the Enable page with the tabs **Enable, Move** under the banner line; the tabs switch pages and the Motors item stays highlighted.
- [ ] Type `deadman` in the search box: only Failsafes is left. Try `home`, then `kp`, then `zzzz` ("No matches."). Press Esc: the full list returns.
- [ ] Overview shows the robot (or "Robot is not set"), the configuration file, the readiness list and the motors; connect and select motors, open it again: the lines turn from amber to green.
- [ ] Select the motors. On Battery change the minimum bus voltage (press Return): a message says "not saved yet"; Failsafes shows the new value in its Min bus voltage row. Return & Dock shows the six home settings. Sensors lists each motor's encoder and absolute sensor.
- [ ] Switch Mode to user: the sidebar lists Test and Monitor only. On the launch menu, **Analyze** opens the Monitor page and **Test** opens user mode.

### The Connection page scrollbar

- [ ] On Connection make the window shorter (or Fit, then drag the bottom edge up): a vertical scrollbar appears and the mouse wheel scrolls the page, so the interfaces, the slave table and the names section can all be reached. Nothing else on the page moves.

### Search on the Test and Monitor pages

- [ ] Test: a **Search** box sits above the table of tests, with a count such as "9 tests". Type part of an id, a name, a DUT or a description: the list narrows and the count reads "N of 9 tests". Type two words in any order: both must match. `zzzz` empties the list; **Clear** (or Esc) brings it back.
- [ ] Click a test, then type a search that still lists it: it stays selected. Type one that hides it: nothing is selected and **Run** asks you to select a test.
- [ ] Monitor: open **Signals to plot**. A **Search** box with a count ("N signals") is in its top row and has the cursor. Type `pos`: only matching signals are listed. Tick one, then search for something else: the ticked signal is still plotted. Clear the box: the full list returns with your ticks.
- [ ] Both search boxes work in user mode too.

### Parameters

- [ ] Parameters is in the sidebar in developer mode and not in user mode (toggle Mode).
- [ ] The motor list at the top has Application and each selected motor. Choose a motor: groups Limits, Home, Manual, Control and Mechanics appear on the left with counts.
- [ ] Double-click a value, type a new one, press Return: the row turns amber (unsaved) and the status line says what changed. Type a bad value (letters, or too large): it is refused with a sentence.
- [ ] Go to Failsafes (the Limits page) for that motor: the value you changed shows there. Change it there instead; go back to Parameters: it shows there.
- [ ] Search for `home`: only matching rows remain. Tick Modified only: only your changes.
- [ ] **Save**, then the row turns green (differs from the default, saved). **Reset selected** returns it to the default (amber until saved). **Revert** goes back to the saved file.
- [ ] **Export** writes a JSON file; change a value; **Import** that file: the value returns.

### Robots

- [ ] Robots is in the sidebar in developer mode and not in user mode.
- [ ] Five cards with **photos**: Torso Arm (the black arm on white), A2 with the label **A2**, A2.5 Wheelbase with **A2.5**, A3 with **A3**, and A3 Wheelbase (the A3's upper body on the wheelbase column) with **A3**. Each card shows its category and "N configurations". The top strip says "Robot is not set". The page scrolls when the window is short.
- [ ] Click the chips All, Arm, Walking, Wheelbase: the cards filter and the note says how many are showing.
- [ ] Click a card: it highlights, and the right panel shows its photo, the line **2 CHOOSE ITS SYSTEM CONFIGURATION**, and either its configurations or "No system configuration is saved for this robot yet".
- [ ] Connect the three simulated buses (Connection). Click the Torso Arm card and press **Save current as new ...**: name it. The card now says 1 configuration, the strip shows the Torso Arm, the file name and "3 motors found", and the card carries a green Current mark. Open the saved file in `systems/`: it has `"robot": "torso_arm"` next to the version.
- [ ] **The new flow.** Restart the program, Connect the simulated buses again, but do **not** use Select. Open Robots, click the Torso Arm card, click your configuration (or `arm_rcm.json` after **Assign file ...**), and press **Apply**. The message mentions that the motors are then selected. After you confirm: the status line reads "... loaded for the Torso Arm. 3 of 3 motors selected."; the strip reads "3 motors found, 3 selected"; the top bar reads **Connected - 3 motors**; the Select page shows the three motors ticked and each has its tab.
- [ ] Click the **Also select the motors** tick: it turns to an empty box. Apply again: the file is loaded and nothing is re-selected. Press **Select motors**: the motors are selected.
- [ ] With nothing connected (a fresh start), press Apply or **Select motors**: a message sends you to Connection and nothing changes.
- [ ] **Unassign selected** removes the robot from a file again. On the Robots page the system configuration line at its foot also names the robot.

### Help

- [ ] Choose **Help** in the menu: a window with the contents on the left and a welcome page on the right.
- [ ] Open a book, a chapter and a section from the contents. Use Back and Forward.
- [ ] Type `find home` in the search box: results list topics with a line of text; click one: the words are highlighted in the topic. F3 steps to the next one.
- [ ] Press F1 on the Move tab of Motors: the help opens at the Move chapter of Training, Part 2. F1 on Parameters: the Parameter Manager. F1 on Battery: the Battery chapter of The Configure Window.
- [ ] Press Esc in the search box: the contents return.

### Everything else still works

- [ ] Run a test on the simulator (Test page, Run): PASS, report written to `axddata/`.
- [ ] Enable a motor, move it, Find Home on the simulator.
- [ ] Close from the menu: the program ends, the terminal shows no traceback.

## Part 2 - live on the bench

Only after Part 1 is clean. Before you start: the Axon is powered (32 V bench supply), each Axon is cabled straight to its own Ethernet interface with no switch in the EtherCAT path, the E-stop is wired and released, and the program may open raw Ethernet (`getcap $(readlink -f venv/bin/python)` shows `cap_net_admin,cap_net_raw`). Keep every drive **disabled** until the step that enables one, keep a hand near E-STOP, and make the first moves small.

- [ ] Start `python run_axondrive.py`. The launch screen shows no Simulator tag, and the top bar says **Disconnected** with a green **Connect** button beside it.
- [ ] Connection: the interfaces list shows your adapters. Tick them (not the simulator box) and press **Connect** at the top right. The state turns green, **Connected - N bus(es)**, the slave table lists the real devices, and the **Robots** page opens by itself.
- [ ] Robots: the line under the strip lists the motors found. If exactly one saved configuration fits, the robot is identified, its file loaded and the motors selected by themselves; otherwise choose the robot and a configuration and press **Apply**. The state reads **Connected - N motors** and the Status Log shows each drive's identity.
- [ ] Overview: the readiness lines for interfaces, motors and link are green. Sensors lists the encoders of your real parts.
- [ ] Robots: choose the robot, then **Save current as new ...** (or Assign file ...). **Disconnect**, then press **Connect** again: the robot is identified and its configuration loaded by itself (if exactly one saved configuration fits), and the strip at the top names the robot and the file.
- [ ] Failsafes (the Limits page): check the ceilings
- [ ] Motors, tab Enable:
- [ ] Motors, tab Move: a small jog, then Find Home on one motor with a safe load. On the banner the cycles count up and **wkc miss** stays at 0.
- [ ] With the drives **disabled**, unplug one motor's cable: the top bar turns amber **Link lost** and the button offers **Connect**. Plug it back and press **Connect**. Never pull a cable with a drive enabled.
- [ ] Test: search for the test you want (for example `tm01`), run it only when the fixture is ready: PASS, and a report in `axddata/`.
- [ ] Monitor: in **Signals to plot** search `pos`, tick a signal: it draws live. **Save CSV ...** writes to `monitor_data/`.
- [ ] Close from the menu: the motors are brought to a stop and de-energized, and the terminal shows no traceback.

Report anything that fails with the terminal output and the Status Log.
