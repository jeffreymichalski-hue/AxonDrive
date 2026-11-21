"""The IMU view of the Analyze window (the Monitor page's IMU switch): one IMU picked from those the Sensors page knows (a board's,
a VN-100 on USB, the simulated one), recorded by imu_track.ImuTrack, its channels ticked on the left and plotted on the strip chart
as a motor's signals are - the zero-corrected, the calibrated-not-zeroed and the raw attitude, the angular velocity and acceleration, the acceleration, the g forces,
the linear acceleration, velocity and position estimates - a 3-D track of the position estimate beside the chart, and under it the
g-force table for the shaker table: X, Y, Z and the vector, instantaneous / minimum / maximum / average, gravity included and gravity
removed, since the last Reset. Save CSV writes every channel of the two minutes kept. Angles, rates and lengths are shown in the
Settings page's units (the application's Units button toggles them): deg / rad, mm / in."""
import math
import threading
import time
import tkinter as tk
from tkinter import ttk

from . import imu_track as IT
from . import sensors as S
from . import theme as T
from .gui import TimeChart
from .gui_sensors import AX_COLORS, CANVAS_BG, _project

MUTED, OK, BAD = T.MUTED, T.OK, T.BAD


class Track3D(tk.Canvas):
    """The position estimate as a path in the world frame (x forward, y right, z down), in the same oblique drafting projection as
    the Sensors page's box: +X to the right, +Z down the screen, +Y toward you as a short slant. Auto-scaled to the path; the newest
    point marked."""

    def __init__(self, parent, width=300, height=300):
        super().__init__(parent, width=width, height=height, bg=CANVAS_BG, highlightthickness=1, highlightbackground=T.EDGE)

    def draw(self, points, title="", kept=()):
        """points: the track since the last clear; kept: earlier tracks (one list each), drawn dimmer behind it."""
        self.delete("all"); w = int(self.winfo_width() or int(self["width"])); h = int(self.winfo_height() or int(self["height"]))
        if w < 40 or h < 40:
            w, h = 300, 300
        cx, cy = w * 0.5, h * 0.5
        self.create_text(8, 6, anchor="nw", text=title or "3-D track (position estimate)", fill="#adb5bd", font=("TkDefaultFont", 9, "bold"))
        self.create_text(w - 8, 6, anchor="ne", text="+X right  +Y toward you  +Z down", fill="#6c7a89", font=("TkFixedFont", 8))
        kept = [k for k in kept if k]
        if not points and not kept:
            self.create_text(cx, cy, text="no track yet", fill="#8a949b"); return
        allpts = [p for k in kept for p in k] + list(points)
        ext = max(max(abs(v) for p in allpts for v in p), 5e-4)                   # at least a millimeter across: a still IMU shows a dot, not noise blown up
        scale = min(w, h) * 0.36 / ext
        for k in kept:                                                            # the tracks kept, dimmer, oldest first
            coords = []
            for p in k:
                x, y, _ = _project(p); coords.extend((cx + x * scale, cy + y * scale))
            if len(coords) >= 4:
                self.create_line(*coords, fill="#2a6f78", width=1)
        if kept:
            self.create_text(w - 8, h - 8, anchor="se", text="%d earlier track%s kept" % (len(kept), "" if len(kept) == 1 else "s"), fill="#8a949b", font=("TkFixedFont", 8))
        if not points:
            return
        for v, name in (((1, 0, 0), "X"), ((0, 1, 0), "Y"), ((0, 0, 1), "Z")):
            x, y, _ = _project(v); L = min(w, h) * 0.42
            self.create_line(cx, cy, cx + x * L, cy + y * L, fill=AX_COLORS[name], width=2, arrow="last", arrowshape=(8, 10, 3))
            self.create_text(cx + x * L * 1.1, cy + y * L * 1.1, text="+" + name, fill=AX_COLORS[name], font=("TkDefaultFont", 8, "bold"))
        coords = []
        for p in points:
            x, y, _ = _project(p); coords.extend((cx + x * scale, cy + y * scale))
        if len(coords) >= 4:
            self.create_line(*coords, fill="#3bc9db", width=2, smooth=False)
        x, y, _ = _project(points[-1]); px, py = cx + x * scale, cy + y * scale
        self.create_oval(px - 4, py - 4, px + 4, py + 4, fill="#ffa94d", outline="")
        self.create_text(8, h - 8, anchor="sw", text="scale: %.3g mm across   now x %+.2f  y %+.2f  z %+.2f mm" % (2000 * ext, 1000 * points[-1][0], 1000 * points[-1][1], 1000 * points[-1][2]),
                         fill="#8a949b", font=("TkFixedFont", 8))


class ImuAnalysisPanel(ttk.Frame):
    STAT_COLS = (("now", "now"), ("min", "min"), ("max", "max"), ("mean", "average"))

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.track = None; self.imu = None; self.imus = []
        self.vars = {}; self.selected = list(IT.preset("G force"))
        self.plot_running = True; self.t_end_offset = 0.0; self.frozen_newest = None
        self._closed = False; self._last_rescan = 0.0; self._units_shown = None; self.checks = {}
        self._build()
        self.after(100, self._tick)

    # ------------------------------------------------------------------ building
    def _build(self):
        row = ttk.Frame(self); row.pack(anchor="w", fill="x")
        ttk.Label(row, text="IMU").pack(side="left")
        self.v_imu = tk.StringVar()
        self.cmb_imu = ttk.Combobox(row, textvariable=self.v_imu, state="readonly", width=40); self.cmb_imu.pack(side="left", padx=(4, 8))
        self.cmb_imu.bind("<<ComboboxSelected>>", lambda e: self._pick())
        ttk.Button(row, text="Rescan", width=8, command=self._rescan).pack(side="left", padx=2)
        self.btn_rec = ttk.Button(row, text="Stop recording", width=14, command=self._toggle_record); self.btn_rec.pack(side="left", padx=(8, 2))
        ttk.Button(row, text="Reset track and statistics", width=24, command=self._reset).pack(side="left", padx=2)
        ttk.Button(row, text="Save CSV ...", width=11, command=self._save_csv).pack(side="left", padx=(8, 2))
        self.row_save = row
        self.lbl_status = ttk.Label(row, text="", foreground=MUTED); self.lbl_status.pack(side="left", padx=10)
        row2 = ttk.Frame(self); row2.pack(anchor="w", fill="x", pady=(4, 0))
        self.btn_run = ttk.Button(row2, text="■ Stop plot", width=12, command=self._toggle_plot); self.btn_run.pack(side="left")
        ttk.Label(row2, text="   X window (s):").pack(side="left")
        self.var_win = tk.DoubleVar(value=10.0)
        e = ttk.Entry(row2, textvariable=self.var_win, width=7); e.pack(side="left", padx=2)
        e.bind("<Return>", lambda ev: self._redraw())
        ttk.Button(row2, text="Zoom in", width=8, command=lambda: self._zoom(0.5)).pack(side="left", padx=2)
        ttk.Button(row2, text="Zoom out", width=9, command=lambda: self._zoom(2.0)).pack(side="left", padx=2)
        ttk.Button(row2, text="Newest", width=7, command=self._go_live).pack(side="left", padx=6)
        self.var_live = tk.BooleanVar(value=True)
        self.var_track3d = tk.BooleanVar(value=True)
        ttk.Checkbutton(row2, text="3-D track", variable=self.var_track3d, command=self._track_toggle).pack(side="left", padx=(10, 2))
        self.var_mode = tk.StringVar(value="shaker")
        self.cmb_mode = ttk.Combobox(row2, textvariable=self.var_mode, state="readonly", width=24, values=("shaker (vibration)", "free (dead reckoning)", "arm (attitude x lever)"))
        self.cmb_mode.set("shaker (vibration)"); self.cmb_mode.pack(side="left", padx=(2, 2))
        self.cmb_mode.bind("<<ComboboxSelected>>", lambda e: self._mode_changed())
        ttk.Label(row2, text="Preset:").pack(side="left", padx=(12, 2))
        for name in IT.PRESETS:
            ttk.Button(row2, text=name, width=9, command=lambda n=name: self._set(IT.preset(n))).pack(side="left", padx=1)
        ttk.Button(row2, text="Clear", width=6, command=lambda: self._set([])).pack(side="left", padx=(6, 1))
        ttk.Label(row2, text="sampled at up to %d Hz; %d s kept" % (IT.RATE_HZ, IT.KEEP_S), foreground=MUTED).pack(side="left", padx=10)
        body = ttk.Frame(self); body.pack(fill="both", expand=True, pady=(4, 0))
        left = ttk.Frame(body, width=290); left.pack(side="left", fill="y"); left.pack_propagate(False)
        self.canvas = tk.Canvas(left, highlightthickness=0, width=290, bg=T.BG)
        sb = ttk.Scrollbar(left, orient="vertical", command=self.canvas.yview); self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = ttk.Frame(self.canvas)
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win, width=e.width))
        self._fill_signals()
        # the chart and the 3-D track share a paned window: drag the sash between them to give the track more room (0.8.74)
        self.split = tk.PanedWindow(body, orient="horizontal", sashwidth=8, sashrelief="raised", bd=0); self.split.pack(side="left", fill="both", expand=True, padx=(6, 0))
        mid = ttk.Frame(self.split)
        self.chart = TimeChart(mid, width=700, height=360); self.chart.set_names(self.selected)
        self.chart.pack(fill="both", expand=True)
        self.xscroll = ttk.Scrollbar(mid, orient="horizontal", command=self._xscroll); self.xscroll.pack(fill="x")
        self.split.add(mid, minsize=300, stretch="always")
        self.right = ttk.Frame(self.split)
        self.track3d = Track3D(self.right, width=300, height=300); self.track3d.pack(fill="both", expand=True)
        trow = ttk.Frame(self.right); trow.pack(fill="x", pady=(4, 0))                  # under the 3-D track, above the statistics
        self.var_keep = tk.BooleanVar(value=False)
        ttk.Checkbutton(trow, text="Keep previous tracks", variable=self.var_keep).pack(side="left")
        ttk.Button(trow, text="Clear tracks", width=11, command=self.clear_tracks).pack(side="left", padx=(8, 0))
        lrow = ttk.Frame(self.right); lrow.pack(fill="x", pady=(2, 0))                   # the arm mode's lever, from the joint to the IMU, in the IMU's axes
        ttk.Label(lrow, text="Lever (mm) x").pack(side="left")
        self.v_lever = [tk.StringVar(value="%g" % (1000 * v)) for v in IT.LEVER_DEFAULT]
        for i, lab in enumerate(("", "y", "z")):
            if lab:
                ttk.Label(lrow, text=lab).pack(side="left", padx=(4, 0))
            e = ttk.Entry(lrow, textvariable=self.v_lever[i], width=6); e.pack(side="left", padx=2)
            e.bind("<Return>", lambda ev: self._lever_changed()); e.bind("<FocusOut>", lambda ev: self._lever_changed())
        ttk.Label(lrow, text="(arm mode)", foreground=MUTED).pack(side="left", padx=(4, 0))
        self.kept = []; self._track_t0 = None                                           # the tracks kept; when the track being drawn started
        self.split.add(self.right, minsize=220, stretch="never", width=320)
        # the g-force table: shown while a g-force channel is ticked for plotting
        bottom = ttk.Frame(self); self.bottom = bottom; self._bottom_shown = False
        self.stat_labels = {}
        for key, title in (("g", "G force, gravity included (as read)"), ("gl", "G force, gravity removed (linear, the shaker's figure)")):
            lf = ttk.LabelFrame(bottom, text=title, padding=(8, 4)); lf.pack(side="left", fill="x", expand=True, padx=(0, 8))
            ttk.Label(lf, text="", width=7).grid(row=0, column=0)
            for j, (_, head) in enumerate(self.STAT_COLS):
                ttk.Label(lf, text=head, foreground=MUTED, width=9, anchor="e").grid(row=0, column=1 + j)
            ttk.Label(lf, text="unit", foreground=MUTED, width=4).grid(row=0, column=5)
            for i, (ax, name) in enumerate(IT.STAT_AXES):
                ttk.Label(lf, text=name, foreground=AX_COLORS.get(ax.upper(), T.TEXT), font=("TkDefaultFont", 9, "bold")).grid(row=1 + i, column=0, sticky="w")
                for j, (col, _) in enumerate(self.STAT_COLS):
                    lbl = ttk.Label(lf, text="-", width=9, anchor="e", font=("TkFixedFont", 10)); lbl.grid(row=1 + i, column=1 + j, sticky="e")
                    self.stat_labels[(key, ax, col)] = lbl
                ttk.Label(lf, text="g", foreground=MUTED).grid(row=1 + i, column=5)
        self.lbl_since = ttk.Label(bottom, text="", foreground=MUTED, justify="left"); self.lbl_since.pack(side="left", anchor="n")
        self._show_stats(any(k.startswith(("g_", "gl_")) for k in self.selected))

    def _fill_signals(self):
        for w in self.inner.winfo_children():
            w.destroy()
        keep = {k: v.get() for k, v in self.vars.items()}
        self.vars = {}
        self.checks = {}; units = self.units()
        for group, items in IT.catalog().items():
            lf = ttk.LabelFrame(self.inner, text=group, padding=(6, 2)); lf.pack(fill="x", padx=4, pady=2)
            for d in items:
                v = tk.BooleanVar(value=keep.get(d["name"], d["name"] in self.selected)); self.vars[d["name"]] = v
                cb = ttk.Checkbutton(lf, text="%s [%s]" % (d["label"], IT.unit_of(d["name"], units)), variable=v, command=self._changed); cb.pack(anchor="w")
                self.checks[d["name"]] = cb
        self._units_shown = dict(units)

    def units(self):
        """The Settings page's units, as the application holds them (the Units button toggles them): angle deg / rad, length mm / in."""
        return {"angle": getattr(self.app, "units", "deg") or "deg", "length": getattr(self.app, "units_linear", "mm") or "mm"}

    def _apply_units(self):
        """The units changed: the checkbox captions, the chart's band labels and the next CSV follow."""
        units = self.units()
        if units == self._units_shown:
            return
        self._units_shown = dict(units)
        for name, cb in self.checks.items():
            cb.configure(text="%s [%s]" % (IT.describe(name)["label"], IT.unit_of(name, units)))

    # ------------------------------------------------------------------ the IMUs
    def _sensors_page(self):
        try:
            from . import config_pages as CP
            return self.app.page_widgets.get(CP.PAGE["sensors"])
        except Exception:
            return None

    def _label(self, imu):
        try:
            from .gui_sensors import SensorsPage
            name = SensorsPage._imu_name(imu); iface = SensorsPage._interface(imu)
        except Exception:
            name, iface = getattr(imu, "kind", "IMU"), getattr(imu, "host", "")
        sn = getattr(imu, "serial_no", None) or getattr(imu, "serial", None)
        return "%s - %s%s" % (name, iface, (" (serial %s)" % sn) if sn else "")

    def _rescan(self):
        page = self._sensors_page()
        if page is not None:
            try:
                page.refresh()
            except Exception as e:
                self.app.log("analyze: IMU rescan: %s" % e)
        self.refresh()

    def refresh(self):
        """The page is shown (or Rescan): list the IMUs the Sensors page knows; keep the one recorded if it is still there."""
        page = self._sensors_page()
        key = tuple(id(mo["master"]) for mo in (getattr(self.app, "motors", []) or []))
        if page is not None and (key != getattr(self, "_motors_key", None) or not getattr(page, "imus", [])):
            self._motors_key = key
            try:
                page.refresh()                                                  # the motors changed since the Sensors page last looked
            except Exception as e:
                self.app.log("analyze: IMU list: %s" % e)
        imus = list(getattr(page, "imus", []) or []) if page is not None else []
        if not imus:
            try:
                imus = S.find_imus(getattr(self.app, "motors", []) or [])
            except Exception:
                imus = []
        self.imus = imus
        labels = [self._label(i) for i in imus]
        self.cmb_imu["values"] = labels
        if self.imu is not None and self.imu in imus:
            self.v_imu.set(self._label(self.imu))
        elif labels:
            self.v_imu.set(labels[0]); self._pick()
        else:
            self.v_imu.set(""); self.lbl_status.configure(text="no IMU: open Configure > Sensors (or Connect a VN-100 on USB), then Rescan")

    def _pick(self):
        want = self.v_imu.get()
        imu = next((i for i in self.imus if self._label(i) == want), None)
        if imu is None or imu is self.imu:
            return
        self._stop_track()
        self.imu = imu
        cal = self._cal_frame(imu)
        self.track = IT.ImuTrack(imu, cal_frame=cal, log=self.app.log); self.track.set_mode(self._mode()); self.track.set_lever(self._lever())
        self.kept = []; self._track_t0 = None
        self.track.start()
        self.btn_rec.configure(text="Stop recording")
        self.app.log("analyze: recording the IMU %s%s" % (want, "" if cal else " (no accelerometer calibration frame on record: the calibrated attitude equals the raw one)"))

    def _cal_frame(self, imu):
        """The reference frame the accelerometer calibration stored for this IMU, from the Sensors page's records (0.8.69 and on)."""
        try:
            from .gui_sensors import load_records
            sn = getattr(imu, "serial_no", None) or getattr(imu, "serial", None)
            key = ("serial:%s" % sn) if sn else ("host:%s" % getattr(imu, "host", "?"))
            rec = load_records().get(key, {}).get("accel", {})
            m = rec.get("ref_frame")
            return m if m and S.is_rotation(m) else None
        except Exception:
            return None

    def _stop_track(self):
        if self.track is not None:
            self.track.stop()
        self.track = None; self.imu = None

    def _toggle_record(self):
        if self.track is None:
            self.imu = None; self._pick()
        elif self.track.running:
            self.track.stop(); self.btn_rec.configure(text="Start recording")
        else:
            self.track.start(); self.btn_rec.configure(text="Stop recording")

    def _reset(self):
        """Reset track and statistics: the velocity, position and g-force statistics start over; the track drawn so far is kept
        (dimmer) when Keep previous tracks is ticked, cleared otherwise."""
        if self.track is not None:
            self._new_track(keep=bool(self.var_keep.get()))
            self.track.reset(); self.frozen_newest = None
            self.lbl_since.configure(text="hold the IMU still for half a second: the bias is being measured")

    def _new_track(self, keep):
        """The track being drawn ends here: kept behind the next one, or dropped."""
        if self.track is None:
            return
        if keep:
            pts = self.track.track_since(self._track_t0)
            if len(pts) >= 2:
                self.kept.append(pts); self.kept = self.kept[-12:]
        else:
            self.kept = []                                                              # the box clear: the previous tracks go with it
        self._track_t0 = self.track.hist.newest_t() or time.monotonic()

    def clear_tracks(self, reset=False):
        """The Clear tracks button (and the imu_track_clear test step with reset=True): every track goes - the kept ones and the one
        being drawn; with reset the velocity, position and statistics start over as well."""
        self.kept = []
        if self.track is not None:
            self._track_t0 = self.track.hist.newest_t() or time.monotonic()
            if reset:
                self.track.reset(); self.frozen_newest = None
        self.track3d.draw([], kept=())

    # ------------------------------------------------------------------ the signals
    def _changed(self):
        self.selected = [k for k in IT.NAMES if k in self.vars and self.vars[k].get()]
        self.chart.set_names(self.selected)
        self._show_stats(any(k.startswith(("g_", "gl_")) for k in self.selected))

    def _show_stats(self, on):
        """The g-force table appears with the g-force channels and goes when none is plotted."""
        if on and not self._bottom_shown:
            self.bottom.pack(fill="x", pady=(6, 0))
        elif not on and self._bottom_shown:
            self.bottom.pack_forget()
        self._bottom_shown = bool(on)

    def _set(self, names):
        for k, v in self.vars.items():
            v.set(k in names)
        self._changed()

    def _mode(self):
        return (self.var_mode.get() or "shaker").split(" ")[0]

    def _mode_changed(self):
        if self.track is not None:
            self.track.set_mode(self._mode()); self._lever_changed()

    def _lever(self):
        out = []
        for v in self.v_lever:
            try:
                out.append(float(v.get()) / 1000.0)
            except (ValueError, tk.TclError):
                out.append(0.0)
        return out

    def _lever_changed(self):
        if self.track is not None and self.track.lever != self._lever():
            self.track.set_lever(self._lever())

    def _track_toggle(self):
        if self.var_track3d.get():
            self.split.add(self.right, minsize=220, stretch="never", width=320)
        else:
            self.split.forget(self.right)

    # ------------------------------------------------------------------ the plot
    def _toggle_plot(self):
        self.plot_running = not self.plot_running
        self.chart.stopped = not self.plot_running
        self.btn_run.configure(text="■ Stop plot" if self.plot_running else "▶ Run plot")
        if self.plot_running:
            self.frozen_newest = None; self._go_live()
        elif self.track is not None:
            self.frozen_newest = self.track.hist.newest_t()

    def _go_live(self):
        self.var_live.set(True); self.t_end_offset = 0.0; self._redraw()

    def _zoom(self, factor):
        try:
            win = float(self.var_win.get())
        except (ValueError, tk.TclError):
            win = 10.0
        self.var_win.set(round(max(0.05, min(IT.KEEP_S, win * factor)), 3)); self._redraw()

    def _xscroll(self, *args):
        if self.track is None:
            return
        span = max(self.track.history_span_s(), 1e-6)
        try:
            win = float(self.var_win.get())
        except (ValueError, tk.TclError):
            win = 10.0
        if args[0] == "moveto":
            frac = float(args[1])
        else:
            cur = self.xscroll.get()[0]
            frac = cur + float(args[1]) * (win / span) * (0.1 if args[2] == "units" else 1.0)
        frac = max(0.0, min(1.0 - win / span if span > win else 0.0, frac))
        self.t_end_offset = max(0.0, span - win - frac * span)
        self.var_live.set(False); self._redraw()

    def _redraw(self):
        tr = self.track
        if tr is None:
            self.chart.delete("all"); return
        try:
            win = max(0.05, float(self.var_win.get()))
        except (ValueError, tk.TclError):
            win = 10.0
        if self.var_live.get() and self.plot_running:
            self.t_end_offset = 0.0
        offset = self.t_end_offset
        newest = tr.hist.newest_t()
        if not self.plot_running and self.frozen_newest is not None and newest is not None:
            offset += max(0.0, newest - self.frozen_newest)
        if self.chart.names != self.selected:
            self.chart.set_names(self.selected)
        units = self.units()
        t_rel, series = tr.history_window(self.selected, offset, win, units=units)
        self.chart.display_names = {k: "%s [%s]" % (IT.describe(k)["label"], IT.unit_of(k, units)) for k in self.selected}
        self.chart.draw(t_rel, series, win, offset)
        span = max(tr.history_span_s(), 1e-6)
        if span > win:
            lo = (span - win - self.t_end_offset) / span; self.xscroll.set(lo, lo + win / span)
        else:
            self.xscroll.set(0.0, 1.0)

    def _tick(self):
        if self._closed:
            return
        try:
            if self.winfo_ismapped():
                tr = self.track
                if tr is None:
                    if not self.imus and time.monotonic() - self._last_rescan > 3.0:
                        self._last_rescan = time.monotonic(); self.refresh()
                else:
                    self._apply_units()
                    self._redraw()
                    tab = tr.stat_table()
                    for key in ("g", "gl") if self._bottom_shown else ():
                        for ax, _ in IT.STAT_AXES:
                            st = tab[key][ax]
                            for col, _ in self.STAT_COLS:
                                v = st[col]
                                self.stat_labels[(key, ax, col)].configure(text=("%+.3f" % v) if v == v else "-")
                    if self.var_track3d.get():
                        self.track3d.draw(tr.track_since(self._track_t0), kept=self.kept)
                    if tr.reset_t is not None:
                        since = time.monotonic() - tr.reset_t
                        self.lbl_since.configure(text="statistics since Reset, %.0f s ago\n%d samples kept, %.1f s\nvelocity and position: %s" % (since, tr.samples, tr.history_span_s(),
                                                 "the lever turned by the attitude (arm)" if tr.mode == "arm" else ("held, the IMU is still" if tr.still else ("leaky (shaker)" if tr.mode == "shaker" else "integrated: they drift"))))
                    st = ("recording" if tr.running else "stopped") + (", streaming" if tr.ok else ", NO DATA") + (", still" if tr.still else ", moving") + ((" - " + tr.error) if tr.error and not tr.ok else "")
                    self.lbl_status.configure(text=st, foreground=OK if tr.ok else BAD)
        except Exception as e:
            try:
                self.lbl_status.configure(text="analyze IMU: %s" % e, foreground=BAD)
            except Exception:
                pass
        finally:
            self.after(100, self._tick)

    def _save_csv(self):
        from tkinter import filedialog
        if self.track is None:
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", initialdir=self.app._data_dir("monitor_data"),
                                            initialfile="axondrive_imu_%s.csv" % time.strftime("%Y%m%d_%H%M%S"))
        if path:
            tr = self.track; units = self.units()
            def work():
                n = tr.save_history_csv(path, units=units)
                self.app.ui_call(lambda: self.app.log("saved %d IMU samples (%.1f s) to %s" % (n, tr.history_span_s(), path)))
                self.app.ui_call(lambda: self.app._saved_note(self.row_save, path))
            threading.Thread(target=work, daemon=True).start()

    def close(self):
        self._closed = True; self._stop_track()
