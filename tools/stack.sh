#!/bin/bash
# Print the native (C) backtrace of AxonDrive's display thread, for a window that stopped with no Python frame above mainloop.
#   bash tools/stack.sh            (needs gdb: sudo apt install gdb)
PID=$(pgrep -f run_axondrive.py | head -1)
[ -z "$PID" ] && { echo "AxonDrive is not running"; exit 1; }
sudo gdb -p "$PID" -batch -ex "set pagination off" -ex "thread 1" -ex "bt 25" -ex "info threads" 2>/dev/null | grep -v "^\[New LWP\|^\[Thread debugging\|^Using host"
