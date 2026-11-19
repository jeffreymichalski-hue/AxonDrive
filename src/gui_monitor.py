"""A Monitor in its own window: motor, signal picker, window length, strip chart, on its own timer. It reads the masters' histories
through bounded copies (master.history_window) and never touches the test, the pages or the result panel, so it can be opened from the
Test window while a test runs and keeps working while the result panel waits to be acknowledged (0.8.61)."""
import tkinter as tk
from tkinter import ttk

from . import signals as SIG
from . import theme as T
from .gui import TimeChart


class MonitorWindow(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("AxonDrive Monitor")
        self.geometry("1180x640")
        self.minsize(700, 400)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.vars = {}                          # signal name -> BooleanVar
        self.selected = []
        self.imu_window = None
        self._closed = False
        self._build()
        self._tick()

    def _build(self):
        top = ttk.Frame(self, padding=6); top.pack(fill="x")
        ttk.Label(top, text="Motor").pack(side="left")
        self.v_motor = tk.StringVar()
        self.cmb_motor = ttk.Combobox(top, textvariable=self.v_motor, state="readonly", width=24); self.cmb_motor.pack(side="left", padx=(4, 12))
        self.cmb_motor.bind("<<ComboboxSelected>>", lambda e: self._fill_signals())
        ttk.Label(top, text="Window (s)").pack(side="left")
        self.v_win = tk.StringVar(value="5")
        ttk.Combobox(top, textvariable=self.v_win, values=("1", "2", "5", "10", "30", "60"), width=5, state="readonly").pack(side="left", padx=(4, 12))
        ttk.Label(top, text="Preset").pack(side="left")
        for name in ("Physical", "Mechanical", "Electrical", "Temperature", "IMU", "Faults"):
            ttk.Button(top, text=name, width=11, command=lambda n=name: self._preset(n)).pack(side="left", padx=2)
        ttk.Button(top, text="Clear", width=7, command=lambda: self._set([])).pack(side="left", padx=(8, 2))
        ttk.Button(top, text="IMU ...", width=7, command=self.open_imu).pack(side="left", padx=(8, 2))
        ttk.Button(top, text="Close", width=7, command=self.close).pack(side="right")
        self.lbl = ttk.Label(top, text="", foreground=T.MUTED); self.lbl.pack(side="right", padx=8)
        body = ttk.Frame(self); body.pack(fill="both", expand=True)
        left = ttk.Frame(body, width=300); left.pack(side="left", fill="y"); left.pack_propagate(False)
        self.canvas = tk.Canvas(left, highlightthickness=0, width=300)
        sb = ttk.Scrollbar(left, orient="vertical", command=self.canvas.yview); self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = ttk.Frame(self.canvas)
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win, width=e.width))
        self.chart = TimeChart(body, width=860, height=560); self.chart.pack(side="left", fill="both", expand=True, padx=(6, 6), pady=(0, 6))
        self._fill_motors()

    # ---- the motors and their signals
    def _motors(self):
        return [mo for mo in (getattr(self.app, "motors", []) or []) if getattr(mo.get("master"), "running", False)]

    def _label(self, mo):
        return mo["cfg"].label() if mo.get("cfg") else "node %d" % mo.get("node", 0)

    def _fill_motors(self):
        mos = self._motors()
        labels = [self._label(mo) for mo in mos]
        self.cmb_motor["values"] = labels
        if labels and self.v_motor.get() not in labels:
            self.v_motor.set(labels[0]); self._fill_signals()
        elif not labels:
            self.v_motor.set(""); self.lbl.configure(text="no running motor")

    def _master(self):
        for mo in self._motors():
            if self._label(mo) == self.v_motor.get():
                return mo["master"], mo
        return None, None

    def _fill_signals(self):
        for w in self.inner.winfo_children():
            w.destroy()
        m, mo = self._master()
        if m is None:
            return
        names = sorted(set(list(m.hist.keys()) + list(getattr(m, "telemetry", {}).keys())))
        drive = getattr(m, "drive_kind", None) or getattr(m, "motor_type", "rotary")
        cat = SIG.catalog(names, drive)
        keep = {k: v.get() for k, v in self.vars.items()}
        self.vars = {}
        for c, groups in cat.items():
            lf = ttk.LabelFrame(self.inner, text=c, padding=(6, 2)); lf.pack(fill="x", padx=4, pady=2)
            for g, items in groups.items():
                if g:
                    ttk.Label(lf, text=g, foreground=T.MUTED).pack(anchor="w")
                for d in items:
                    v = tk.BooleanVar(value=keep.get(d["name"], False)); self.vars[d["name"]] = v
                    ttk.Checkbutton(lf, text="%s%s" % (d["label"], (" [%s]" % d["unit"]) if d.get("unit") else ""), variable=v, command=self._changed).pack(anchor="w")
        self._changed()

    def _changed(self):
        self.selected = [k for k in sorted(self.vars) if self.vars[k].get()]
        self.chart.set_names(self.selected)

    def _set(self, names):
        for k, v in self.vars.items():
            v.set(k in names)
        self._changed()

    def _preset(self, name):
        m, _ = self._master()
        if m is None:
            return
        self._set(SIG.preset(name, list(self.vars.keys())))

    # ---- the drawing
    def _tick(self):
        if self._closed:
            return
        try:
            m, mo = self._master()
            if m is None or not m.running:
                self._fill_motors()
            else:
                try:
                    win = float(self.v_win.get())
                except ValueError:
                    win = 5.0
                if self.selected:
                    t_rel, series = m.history_window(self.selected, 0.0, win)
                    series = {k: [self.app._disp_value_for(m, k, v) for v in vals] for k, vals in series.items()}
                    self.chart.display_names = {k: self.app._disp_name_for(m, k) for k in self.selected}
                    self.chart.draw(t_rel, series, win, 0.0)
                    self.lbl.configure(text="%s: %d signal(s), %d samples in view" % (self.v_motor.get(), len(self.selected), len(t_rel)))
                else:
                    self.chart.delete("all"); self.lbl.configure(text="tick signals on the left")
        except Exception as e:
            self.lbl.configure(text="monitor: %s" % e)
        finally:
            self.after(100, self._tick)

    def open_imu(self):
        """The IMU view (gui_imu_analysis) in its own window, for the IMUs the Sensors page knows (a board's in user mode)."""
        w = self.imu_window
        if w is not None and w.winfo_exists():
            w.deiconify(); w.lift(); return w
        from .gui_imu_analysis import ImuAnalysisPanel
        w = tk.Toplevel(self); w.title("AxonDrive Monitor - IMU"); w.geometry("1280x720"); w.minsize(900, 500)
        panel = ImuAnalysisPanel(w, self.app); panel.pack(fill="both", expand=True, padx=6, pady=6); panel.refresh()
        def close():
            panel.close(); w.destroy()
        w.protocol("WM_DELETE_WINDOW", close); self.imu_window = w
        return w

    def close(self):
        self._closed = True
        try:
            self.app.monitor_window = None
        except Exception:
            pass
        self.destroy()
