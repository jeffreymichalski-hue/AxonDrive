# Quick Start

*A tour of the screens in the order you meet them. The training guides have the detail.*

## 1. Run a test (operator)

1. Start AxonDrive: `python run_axondrive.py`.
2. On the launch screen choose **Test**. The Test page lists every test in `tests/`.
3. Click a test. Its id tells you what it is for: `t...` rotary single-axis, `tL...` linear single-axis, `tm...` multi-axis.
4. Press **Run**. The Progress table fills in. When it finishes a result window shows PASS in green or FAIL in red.
5. **Show Report** opens the CSV; **Test Next DUT** runs the same test again for the next unit.
   The list is under headings (0.8.111): the FRU and joint a test moves - *Torso > Waist yaw* - and *Bench* for the tests of one actuator. Click a heading's triangle to fold it; pick the test itself, not the heading.
6. **Many runs on one unit (0.8.105).** In the serial number dialog set **Run #** to how many times the test is to run in a row (1 unless changed). The runs follow one another without the result screen; the page reads *running 4 of 50*, **Stop** or an E-stop ends the series, and so does the first run that does not pass unless that box is cleared. The result screen at the end counts the series. Every run has its own folder under `test_results/`, so Analyze > Repeatability compares them.

Stop the run with **Stop**; stop everything at once with **E-STOP**. The full story is in [Training, Part 1](Training_1_User_Mode.md).

## 2. Connect a bench and look at it (engineer)

1. Choose **Configure** on the launch screen. The list down the left is the sidebar ([The Configure Window](50_configure.md)).
2. **Connect:** press **Connect** at the top right (with `--sim` the simulated buses are ticked by default; live, the saved motor ports are, or the wired ports when no order is saved; the **Connection** item shows the interfaces and sets their order). The state changes to **Connected - N bus(es)**.
3. **Robots:** this page opens by itself. It identifies the robot from the motors found, loads its system configuration and selects the motors, and the state changes to **Connected - N motor(s)**. If more than one saved configuration fits, or none does, it says so: choose the robot and a configuration and press **Apply**, or **Browse ...**.
4. **Failsafes** (the limits): check each motor's limits, then **Apply limits**.
5. **Motors**, tab **Enable**: enable a motor. Keep a hand near E-STOP.
6. **Motors**, tab **Move**: try a small move, then Find Home.

Details for each page are in [Training, Part 2](Training_2_Developer_Mode.md).

## 3. Try it on the simulator

Start `python run_axondrive.py --sim`, choose **Configure**, tick the simulator box on the Connection page and press Connect. Everything works as on a bench except there is nothing to hurt; use it to learn the screens and to try a test's structure before taking it to hardware.

## 4. Choose the robot

Open **Configure**, then **Robots** in the sidebar. Click the robot type (Torso Arm, A2 Biped, A2.5 Wheelbase, A3 or A3 Wheelbase), pick one of its system configurations and press **Apply** (or **Browse ...** for any file). The interfaces must be connected first; Apply selects the motors too. See [Robots](40_robots.md).

## 5. Change a setting

Open **Configure**, then **Parameters** in the sidebar. Pick the motor (or the application), find the parameter with the search box, double-click its value and type the new one. Save keeps it. See [AxonDrive Parameter Manager](AxonDrive_Parameter_Manager.md).
