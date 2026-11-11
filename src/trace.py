"""AXONDRIVE_TRACE=1: print what the threads are doing to the terminal, with time and thread name, to find a stall without a debugger.
Costs nothing when the variable is not set."""
import os
import sys
import threading
import time

ON = bool(os.environ.get("AXONDRIVE_TRACE"))
_t0 = time.monotonic()


def trace(msg):
    if ON:
        sys.stderr.write("[%8.3f %-14s] %s\n" % (time.monotonic() - _t0, threading.current_thread().name[:14], msg))
        sys.stderr.flush()


QUIET = False      # set by the application when it is closing on purpose: the orderly motor release is not a stall


def watch_main_thread(get_counter, stall_s=5.0, log=None):
    """A plain thread (not Tk): when the main thread's counter has not moved for stall_s, print the main thread's stack, so a blocked
    GUI thread tells where it is blocked. Runs with AXONDRIVE_TRACE=1 only; prints at most once per stall."""
    if not ON:
        return None
    main_ident = threading.main_thread().ident

    def loop():
        import traceback
        last, since, reported = None, time.monotonic(), False
        while True:
            time.sleep(1.0)
            try:
                n = get_counter()
            except Exception:
                continue
            if n != last:
                if reported:
                    trace("main thread moving again (counter %s)" % n)
                last, since, reported = n, time.monotonic(), False
                continue
            if not reported and time.monotonic() - since > stall_s:
                if QUIET:                                  # a normal close: the window waits for the soft release by design
                    since = time.monotonic(); continue
                reported = True
                frame = sys._current_frames().get(main_ident)
                stack = "".join(traceback.format_stack(frame)) if frame is not None else "(no frame)"
                trace("MAIN THREAD STALLED for %.0f s at counter %s; its stack (innermost last):\n    " % (time.monotonic() - since, n) + stack.replace("\n", "\n    "))
                others = []
                for th in threading.enumerate():
                    if th.ident != main_ident and th.ident in sys._current_frames():
                        f = sys._current_frames()[th.ident]
                        top = traceback.extract_stack(f)[-1]
                        others.append("%s @ %s:%d %s" % (th.name[:18], top.filename.split("/")[-1], top.lineno, top.name))
                trace("other threads: " + "; ".join(others))
                if log:
                    try:
                        log("the display thread stalled; its stack is in the terminal (AXONDRIVE_TRACE)")
                    except Exception:
                        pass
    t = threading.Thread(target=loop, name="main-watch", daemon=True)
    t.start()
    return t
