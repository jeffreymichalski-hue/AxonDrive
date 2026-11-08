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
