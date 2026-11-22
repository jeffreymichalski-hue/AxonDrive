"""The Monitor in its own window (the Test window's Monitor): gui_monitor_panel.MonitorPanel on its own timer. It reads the masters'
histories through bounded copies and the IMU recordings the application owns, and never touches the test, the pages or the result
panel, so it can be opened from the Test window while a test runs and keeps working while the result panel waits (0.8.61; one
Monitor for the motors and the IMUs since 0.8.79)."""
import tkinter as tk

from .gui_monitor_panel import MonitorPanel


class MonitorWindow(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("AxonDrive Monitor")
        self.geometry("1280x720")
        self.minsize(900, 500)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self._closed = False
        self.panel = MonitorPanel(self, app, follow_active=False, close_cmd=self.close)
        self.panel.pack(fill="both", expand=True, padx=6, pady=6)
        self.panel.refresh()                                        # the IMUs of the motors connected since the Sensors page last looked
        try:
            sel = getattr(getattr(app, "syscfg", None), "monitor", None)
            if sel and getattr(app, "mon_panel", None) is None:
                self.panel.apply_selection(sel)                     # user mode: the configuration's selection, as the page would show it
        except Exception:
            pass

    def show_imu(self, imu):
        return self.panel.show_imu(imu)

    def close(self):
        self._closed = True
        try:
            self.panel.close()
        except Exception:
            pass
        try:
            self.app.monitor_window = None
        except Exception:
            pass
        self.destroy()
