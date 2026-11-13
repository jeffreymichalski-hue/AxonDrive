#!/usr/bin/env python3
"""Launch AxonDrive, the Axon EtherCAT master GUI.  Use --sim to run without hardware."""
import ctypes
import os
import sys

try:
    # Xlib is not thread-safe unless told so before the display is opened; Tk never asks. With this every X access is serialized,
    # which closes the door on the X-connection hangs seen with the Tk build in /usr/local on AL-0427 (0.8.43).
    if sys.platform.startswith("linux") and os.environ.get("DISPLAY"):
        ctypes.CDLL("libX11.so.6").XInitThreads()
except Exception:
    pass

from src.gui import main

if __name__ == "__main__":
    main()
