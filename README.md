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

The launch screen opens first and stays the frame around everything: **Configure** (developer mode) and **Test** (user mode)
open the application in a window inside it. The window opens fitted to the frame; drag its title bar to move it, its edges and
corners to resize it (it always stays inside the frame), **Fit** or a double-click on the title bar to fill the frame again, and
**Home** to return to the launch screen. The bus stays open while you move between pages. On the launch pages the panel at the
bottom right (cycles, WKC misses, cycle time, position, ESTOP state and the E-STOP button) stays live. Work, Analyze, Settings
and Help are coming soon; Close shuts the application down in order.

The screens use a dark theme to match the launch screen. `AXONDRIVE_THEME=light python run_axondrive.py` (or `"theme": "light"`
in axondrive_settings.json) brings back the earlier light look.
