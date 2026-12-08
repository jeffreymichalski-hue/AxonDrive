# Troubleshooting

*What a message or a symptom means and what to do. Test failures are listed in Training, Part 1, section 8.*

## 1. AxonDrive starts without the launch screen

The terminal prints `the launch screen could not start (...)` and the same line is in the Status Log. The reason is in the brackets.

| It says | Do |
|---|---|
| `Pillow is not installed` | `pip install pillow` in the AxonDrive virtual environment |
| `cannot import name 'winframe' from 'src'` (or another file name) | a file is missing from `src/`; copy it from the release |
| `No module named 'tkinter'` | install Tk: `sudo apt install python3-tk` |

AxonDrive still works without the launch screen: it opens straight into the application. Use `--direct` to start that way on purpose.

## 2. Connecting

| You see | It means | Do |
|---|---|---|
| "no wired Ethernet adapter found" | AxonDrive lists no usable interface | plug in the USB Ethernet adapters before starting; check the raw-socket permission below |
| a test's `enable` step fails with `faults [DRIVER, ESTOP] did not clear` | the E-stop is engaged, or its circuit has no power | release the E-stop (check its 24 V supply), then run again |
| **every** interface answers `could not open interface` (it worked before) | a system update replaced Python and removed its raw-Ethernet permission | grant it again and restart AxonDrive: `sudo setcap cap_net_raw,cap_net_admin+eip $(readlink -f $(which python3))`; check with `getcap $(readlink -f $(which python3))` |
| the Connection page lists the interface but Connect fails | the program may not open raw Ethernet | grant it once: `sudo setcap cap_net_raw,cap_net_admin+eip $(readlink -f venv/bin/python)`; check with `getcap` |
| a motor appears that is not there (a phantom third motor) | a switch in the EtherCAT path | cable each Axon directly to its own interface; keep switches out of the path |
| **Disconnected** stays red after you press **Connect** (top right) | no bus opened | the Connection page shows why (an interface not ticked, no adapter, a cable): fix it and press Connect again |
| **Link lost** | a motor stopped answering | check the cable and the power, then press **Connect** at the top right |
| wkc miss counts up | frames are being lost on that bus | the cable or connector under test is the suspect |

## 3. The windows

| Symptom | Do |
|---|---|
| the application window is off to one side or too small | click the **square icon** to fit it to the frame, and again to return it to three quarters and centered |
| the window will not get larger | it cannot be larger than the frame; resize the main window first |
| the screens look wrong in dark colors | start with `AXONDRIVE_THEME=light` and tell the developers what looked wrong |

## 4. Safety

- Keep the E-stop wired and released before you enable a drive.
- Do not pull EtherCAT cables while a drive is enabled; use Stop or E-STOP first.
- Close AxonDrive from the menu's **Close** (or the window's X) so the motors are brought to a stop and de-energized in order.


## The application stops updating during a test

Start it with tracing and watch the terminal: `AXONDRIVE_TRACE=1 python run_axondrive.py --sim`. Every test step prints a start and an end line, the GUI prints a heartbeat (`tick N: ...`) every two seconds, and the recorder prints a line per pass. When it stalls, the last lines say which thread stopped: a step with a start and no end is waiting on the drives (read its DETAIL once it ends); a heartbeat that stops means the window's own refresh stopped (send the lines to the developer). `python -X faulthandler run_axondrive.py --sim &` then `kill -ABRT %1` from the same terminal prints every thread's stack.


## Two Tcl/Tk installations on the laptop

AL-0427 carries a Tcl/Tk 8.6.9 built from source in /usr/local for the Sifos tools, and Python's tkinter loads it in preference to Ubuntu's 8.6.14 (`python -c "import tkinter; print(tkinter.Tcl().eval('info patchlevel'))"` says which). The interpreter carries file capabilities for EtherCAT raw sockets, which makes the loader ignore `LD_LIBRARY_PATH`, so the choice cannot be overridden from the environment. AxonDrive is written to work with either; if a Tk-level hang appears (the window stops, the engine keeps running, `bash tools/stack.sh` shows the display thread inside libtk), note which Tk is loaded and what window was being opened at that moment.
