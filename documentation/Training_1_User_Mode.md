# AxonDrive Training, Part 1 - Running Tests (User Mode)

*For operators who run AxonDrive tests and read their results. No test editing, no manual motion. AxonDrive 0.8.112, November 2026.*

## 1. What AxonDrive is

AxonDrive is a laptop program that talks EtherCAT to Apptronik Axon actuators and runs **tests**: fixed sequences of enable, home, move and check steps written down in files, so the same test runs the same way every time. In user mode you see two pages: **Test**, where tests are run, and **Monitor**, where the motors' signals are plotted. Everything else is hidden.

## 2. Before you start

- The bench is cabled: one Ethernet interface per motor on this fixture, no switches in the EtherCAT path, E-stop wired and released.
- Power is on (32 V bench supply) and each motor's link light is lit.
- The laptop user can open raw Ethernet (AxonDrive is normally launched with that already arranged).
- Launch: `python run_axondrive.py` from the AxonDrive folder. The launch screen opens (the Apollo picture and a menu); choose **Test**. The window title and the menu footer show the version.

Choosing **Test** on the launch screen opens user mode. If the button in the top row says **Mode: Developer**, click it once; it toggles to **Mode: User** and the window shows only Test and Monitor. The setting is remembered.

## 3. The header

Three places carry the state. The **top row** of the application has the active motor and its bus state (green when the cyclic exchange is running), the Mode and Units buttons, the E-stop input state, and the **E-STOP** button, which quick-stops every motor and turns every drive off. E-STOP is always available. On the **banner**, bottom left, under the title: the cycle count, **wkc miss** (lost frames - the number to watch on a cable fixture), the cycle time, and the motor's position. At the top right of the **launch frame** above the window: the connection state - **Connected** (green) or **Disconnected** (red), plain text with a dot - and next to it a solid button, **Connect** or **Disconnect**, that changes it. Disconnect brings the motors to rest and closes the buses (it asks first if a drive is enabled); Connect opens them again on the interfaces ticked on the Connection page.

![The connection state and its button in each state](images/topbar_connection.png)

The words are only the state; the solid button beside them is what you press. **Connect** (green) opens the buses and then identifies the robot and selects its motors by itself. **Disconnect** (slate) brings the motors to rest and closes the buses; it asks first if a drive is enabled or a test is running, and stopping a running test saves its result as ABORTED. **Link lost** (amber) means a motor stopped answering: check the cable and the power, then press **Connect**.

## 4. Running a test

![The Test page in user mode](images/user_test_page.png)

*Screenshot from 0.7.2. In 0.8 the screens are dark, the page is a window inside the launch frame, and the cycle and position readouts are on the banner.*

1. **Mode: User.** Click to toggle to developer mode; the setting is remembered. In user mode only Test and Monitor exist.
2. **The sidebar:** in user mode it lists Test and Monitor; click one to switch between them.
3. **Bus line:** the active motor and its state. Here "no bus - plug in the next DUT and press Run" because the last run de-energized everything; the test's system step reconnects.
4. **cycles, wkc miss, cycle time** of the active bus (on the banner, bottom left in 0.8). wkc miss counts lost or late frames: the number to watch on a cable fixture. Then the motor's position (abs / rel / delta).
5. **ESTOP OFF** shows the E-stop input is clear; **E-STOP** quick-stops every motor and turns every drive off. Always available.
6. **Run** starts the selected test; **Stop** aborts it (every motor stopped, drives disabled); **Refresh** re-reads tests/ and moves/.
7. **Import ... / Export ...** copy a test file in or out with its moves. New / Edit / Delete exist only in developer mode.
8. **Outcome:** running, then PASS, FAIL or ABORTED.
9. **The test table:** id (t rotary, tL linear, tm multi-axis), name, DUT and part number, type, step count, description. Click a row to select it. The **Search** box above the table filters the list as you type (every word must appear in the id, name, DUT, type or description); Clear shows all again.
10. **Progress:** one row per step with STATUS (pending, running, pass, fail, skipped, aborted) and DETAIL (what was measured). tm01: a system step, then node 1's list and node 3's list.
11. **Status log:** Show log / Expand log reveal it; Copy all and Save ... keep it. Save it with every report.

### The sequence

1. **Test page.** The table lists every test in `tests/`. Click one. Its id tells you what it is for: `t…` rotary single-axis, `tL…` linear single-axis, `tm…` multi-axis.
2. If the test starts with a **system** step it will connect, load the bench configuration and select every motor by itself. If it does not, an engineer has to connect first (that is a developer-mode page); `tm01` has one.
3. Press **Run**. The Progress table fills in: one row per step with STATUS (running, pass, fail, skipped, aborted) and DETAIL (what was measured). The outcome label next to the buttons shows RUNNING, then PASS, FAIL or ABORTED.
4. **Stop** aborts the run: every motor is told to stop and the drives are disabled.
5. At the end a result window appears: PASS in green or FAIL in red, the DUT and serial, test time, and for a FAIL the failed steps with what was measured. **Show Report** opens the CSV. **Test Next DUT** goes straight on to Run for the same test (0.8.105): the serial prompt opens by itself, or the test starts at once when it asks for no serial; **Close** returns to the Test page.

**The list is grouped (0.8.111).** The tests stand under headings that say what they move: the FRU and joint - *Torso > Waist yaw*, *Torso > Waist pitch (bow)*, *Torso > Waist yaw + Waist pitch (bow)* for a test that moves both - and, after them, *Bench > Rotary actuator* and *Bench > Linear actuator* for the tests of a single actuator on the bench. Each heading shows how many tests it holds and folds at the triangle in front of it. Select the test's own row to run it; a heading is not a test. Search filters the list as before and opens the headings it finds tests under. The **MOTORS** column (0.8.112) names the motors a test runs - `MR_003`, or `ML_001, ML_002` for the coupled pair; a bench test names none and shows the node it addresses and its type, `node 1 (rotary)`. The test list and the Progress list each have a scrollbar at their right.

Serial numbers: a test can require a serial. If it does, a prompt asks for it before the run starts and it goes into the report file name and header.

**Run # - many runs on one unit (0.8.105).** The serial prompt has a **Run #** box, 1 unless you change it. Set it to the number of times the test is to run in a row on this unit and press **RUN Test**: the runs follow one another with nobody at the screen. No result window appears between runs; the next run starts three seconds after the last one ended and the outcome label reads *running 4 of 50*. Each run is a complete run with its own folder, report and logs. The series ends:

- after its last run;
- when you press **Stop** - during a run (that run is ABORTED) or in the three seconds between two runs;
- at an **E-stop**;
- at the first run that does not pass. The box *stop the series at the first run that does not pass* in the prompt is ticked; an engineer may clear it for a soak test that is to run on and count its failures.

The result window at the end shows the last run and the count of the series: *Series: 50 of 50 runs, 49 PASS, 1 not passed - runs 17*. The status log has one line per run.

## 5. Reading the result

![The result window after a PASS](images/user_result_pass.png)

*Screenshot from 0.7.2; the result window is unchanged.*

1. **PASS** in green (FAIL in red, ABORTED in amber): every step on every node passed. When the test could not start - an IMU, the lidar or the motors did not connect - the panel reads **The test did not run** with what to check (a cable, the power; or, when no network port could be opened at all, that AxonDrive has lost its permission to use them, with the command that restores it in the status log - 0.8.120; or that the E-stop is engaged and must be released - 0.8.121); fix it and press Test Next DUT or Run (0.8.119). The panel's three buttons are always in view, and Esc or Enter closes it. On a FAIL the failed steps are listed (the first four; Show Report lists them all) with the measured value and the pass criterion (0.8.117: a failed g-force limit names the IMU it was measured on and shows its bound, such as *min 0.2*, in the Pass Criteria column).
2. **DUT** name and part number from the test, the serial if one was entered, and node 1's identity as read from the firmware (Axon Linear, HW 6.2, firmware 1.7, PB320_03).
3. **Test time, result and timestamp.** tm01 took 56.5 s: about 17 s to home the rotary, 30 s of sine, and the de-energize confirmations.
4. **Test Next DUT** closes this window and goes to Run for the same test: the serial prompt opens with the last serial selected (scan the next unit, or press Enter for the same one) and its Run # box at 1.
5. **Show Report** opens the CSV: a header block (test, DUT, serial, start, duration) and one row per step with timing and detail.
6. **Close** returns to the Test page with the Progress table still showing this run.
7. **The report path:** axddata/<date_time>-<test id>-<test name>[-SN<serial>].csv, with a .json beside it carrying the raw step results.


- Every step must pass. One failure fails the test; the remaining steps of that motor's list are skipped, other motors finish their own lists.
- **ABORTED** means an operator stopped the run (Stop, E-STOP, or the window closed). A drive fault, a lost link, the coupled-group guard, a supply sag below the configured floor, or a motor that stops following its sine is a **FAIL** of that step, with the reason in its DETAIL.
- The DETAIL column is the measurement: for Find Home the stops and travel, for a move whether it reached its target and in how long, for a sync how far apart the motors arrived.
- Reports are in `axddata/`, named by date, test id and test name (and serial). The CSV has a header block and one row per step; the JSON has the same plus the raw step results.
- The status log at the bottom of the window (Show log) has the full story, line by line, with timestamps; Save ... writes it to `status_logs/`. Attach both when reporting a problem.

## 6. What the RCM tester (tm01) does

Three motors: ML_001 and ML_002 (two coupled linears) and MR_003 (a rotary). The test connects and configures the bench, enables all three, has each find its end stops, waits until all three are ready, then runs a 30-second sine wave on all three at once with the two linears kept in step, and finally turns every drive off. PASS means every motor did every step. The sines are +/-10 mm and +/-10 deg with a 4 s period. See the RCM Test Fixture Script Guide for the details.

## 7. The Monitor window

The Monitor (always its own window beside the application window, so it never disturbs a running test; **Monitor** on the launch menu or in the sidebar) plots the signals of the source picked on its tabs: each motor at 400 Hz, **All motors** overlaid, and every IMU the bench knows - a board's, a VN-100 on USB. The list on the left is the signals of that source; the buttons above it keep the list short - **Physical**, **Mechanical**, **Electrical** ... for a motor, **Attitude**, **Rates**, **G force**, **Track** ... for an IMU - each listing one group (they tick nothing; the ticks are yours); **All** lists everything and **Search** narrows the list. Use it while a test runs to see the sine waves and the effort they take. The icon buttons work as the Move page's: Stop / Run plot, Newest, Zoom in / out, Clear plots, **Save CSV** (the last two minutes of every signal to `monitor_data/`). An IMU tab adds Stop / Start recording, Reset track and Rescan, the 3-D track beside the chart (hold the right mouse button and drag to turn it about what is on the screen, the left to move it, the scrollbars when zoomed in; the buttons under it give the six orthogonal views, the Home view and Save track) and, with a g-force channel ticked, the g-force table (per axis and the vector, gravity included and removed, instantaneous / minimum / maximum / average since Reset) under it. A test may carry its own Monitor selection: when it starts, the Monitor shows the source and signals the test's author chose.

## 8. If something goes wrong

| You see | It means | Do |
|---|---|---|
| wkc miss counting up during a test | frames are being lost on that bus | the cable or connector under test is the suspect; note the count in the report |
| "a coupled motor is not enabled" | one of the pair dropped out of operation-enabled | check faults in the log; run again |
| "drive left operation-enabled: faults [...]" | the firmware faulted | the fault name says why (over-current, position, E-stop) |
| "Find Home cannot push" | the motor's limits are wrong for its type | an engineer must fix the configuration (developer mode) |
| "skew ... exceeds the coupling limit" | the two linears moved apart more than allowed | check the mechanism; the drives are already off |
| test says ABORTED | Stop or E-STOP was pressed, or the window was closed | re-run |

Anything else: Save the status log and the report and hand both to the test developer.

## 9. Do not

- Do not switch to developer mode to "fix" a test during production runs; the pages there move motors by hand.
- Do not change files in `tests/`, `moves/` or `systems/`; that is the developer's job, under git.
- Do not pull EtherCAT cables while a drive is enabled; use Stop or E-STOP first.
