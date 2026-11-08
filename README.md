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
pip install pysoem pillow             # pillow draws the launch screen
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
python run_axondrive.py --direct  # skip the launch screen; open in the saved mode
```

The launch screen opens first and stays the frame around everything. **Configure** (developer mode) and **Test** (user mode) open the
application in a window inside it: three quarters of the frame, centered. Drag the title bar to move it, its edges and corners to
resize it (it stays inside the frame), the square icon (or a double-click on the title bar) to fill the frame and again to go back, and
the house icon to return to the launch screen. The bus stays open while you move between pages.

The top bar of the frame shows the connection state at the top right (**Connected - N motors** in green, **Disconnected** in red, amber for
**Connecting ...** and **Link lost**) and, beside it, a solid **Connect** / **Disconnect** button that changes the state (Disconnect brings the
motors to rest and closes the buses; Connect uses the interfaces ticked on the Connection page), with a **Simulator** tag when `--sim` is on. On the launch pages the panel at the
bottom right (cycles, WKC misses, cycle time, position, ESTOP state and the E-STOP button) is live; inside the application window the same
readouts sit on the banner, bottom left, under the title. Work, Analyze, Settings and Help are coming soon; Close shuts the application
down in order.

The screens use a dark theme to match the launch screen. `AXONDRIVE_THEME=light python run_axondrive.py` (or `"theme": "light"` in
axondrive_settings.json) brings back the earlier light look.

**Help** in the launch menu (or **F1** anywhere) opens the help: a table of contents of every guide, topics, and a search box. F1 opens it at the
page you are working on. The help reads the guides in `documentation/` and the topics in `help/` (listed in `help/contents.json`), so a guide has one copy.
`tools/make_pdf.sh file.md` builds a PDF of a guide.

**Configure** is laid out like QGroundControl's Vehicle Configuration: a searchable sidebar (Overview, Connection, Robots, Select, Motors, Sensors, Battery, Collision, Failsafes, Failure Injection, Drive Modes, Joystick, Radio, Return & Dock; then, under a divider, Parameters, Firmware, Test and Monitor).
The old numbered pages are Connection, Select, Failsafes (the Limits page), the two tabs of Motors (Enable, Move), Test and Monitor; the launch menu's **Analyze** opens Monitor.
See `help/50_configure.md`.
After a connect the Robots page opens by itself and identifies the robot from the motors found: when exactly one saved configuration fits, it is loaded and the motors are selected with no further step. By hand it is one flow: choose the robot (photo cards), choose its system configuration (or Load file ... for any file), Apply - which loads the configuration and selects the motors. The motor names and the system configuration controls are on that page. See `help/40_robots.md`. The photos are in `images/robots/`.
Every window (Configure, Test, Analyze, Help, and the simulator view) starts with the same banner, titled for the window, and the E-STOP state and button.
The Test page and the Monitor page's signal panel have a Search box; so has the sidebar.

The **Robots** item of the Configure sidebar (developer mode)
See `help/40_robots.md`.

The **Parameters** item of the Configure sidebar (developer mode)
units and explanation, searchable, with save, revert, reset, export and import. See `documentation/AxonDrive_Parameter_Manager.md`.
