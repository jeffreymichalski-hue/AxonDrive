"""The Monitor: one display for every signal source (0.8.79). The sources are the tabs along the top - each motor, every motor together
("All motors") and every IMU the Sensors page knows (a board's, a VN-100 on USB, the simulated one). The list on the left is the
signals of the source picked, in the groups of its catalog (signals.catalog for a motor, imu_track.catalog for an IMU), and the
buttons above the list keep it short: each lists one group of signals (and ticks the usual set of that group); All lists every one;
Search narrows further. One toolbar serves every source: Stop / Run plot, the X window, Zoom in / out, Newest, the scrollbar through
the two minutes kept, Clear, Save CSV. An IMU source adds Start / Stop recording, Reset track and statistics, Rescan, the 3-D track of
the position estimate beside the chart (drag the sash; Keep previous tracks; the arm mode's lever) and the g-force table under it.

The same panel is the Monitor page of the developer window (it follows the active motor) and the Monitor window of the Test window
(gui_monitor.MonitorWindow, which never touches the running test). An IMU's recording (imu_track.ImuTrack) belongs to the application,
not to a panel: ImuRecorder, in app.imu_recorders, so the page, the window and the test's IMU log / criteria all see one recording,
and it keeps going while another source is shown.

The selection (the source, the group button, the signals ticked, the X window, the track mode and lever) is saved in the system
configuration (Save System Config) and can be written into a test, which applies it when the test is run (Test.monitor)."""
import threading
import time
import tkinter as tk
from tkinter import ttk

from . import imu_track as IT
from . import sensors as S
from . import signals as SIG
from . import theme as T
from .search import matches

MUTED, OK, BAD = T.MUTED, T.OK, T.BAD
MOTOR_GROUPS = SIG.CATEGORIES                                        # the buttons above a motor's list: one per catalog category
IMU_GROUPS = (("Attitude", ("att_", "cal_", "raw_")), ("Rates", ("rate_", "aacc_")), ("Acceleration", ("acc_", "lin_")),
              ("G force", ("g_", "gl_")), ("Velocity", ("vel_",)), ("Track", ("pos_",)))
DEFAULT_MOTOR_GROUP, DEFAULT_IMU_GROUP = "Physical", "G force"
TRACK_MODES = ("shaker (vibration)", "free (dead reckoning)", "arm (attitude x lever)")


# ------------------------------------------------------------------------------------------------- the IMUs and their recordings
def imu_key(imu):
    """The key an IMU is known by across sessions: its serial number, else its host (the Sensors page's records use the same)."""
    sn = getattr(imu, "serial_no", None) or getattr(imu, "serial", None)
    return ("serial:%s" % sn) if sn else ("host:%s" % getattr(imu, "host", "?"))


def imu_label(imu):
    try:
        from .gui_sensors import SensorsPage
        name = SensorsPage._imu_name(imu); iface = SensorsPage._interface(imu)
    except Exception:
        name, iface = getattr(imu, "kind", "IMU"), getattr(imu, "host", "")
    sn = getattr(imu, "serial_no", None) or getattr(imu, "serial", None)
    return "%s - %s%s" % (name, iface, (" (serial %s)" % sn) if sn else "")


def cal_frame_of(imu):
    """The reference frame the accelerometer calibration stored for this IMU, from the Sensors page's records (0.8.69 and on)."""
    try:
        from .gui_sensors import load_records
        rec = load_records().get(imu_key(imu), {}).get("accel", {})
        m = rec.get("ref_frame")
        return m if m and S.is_rotation(m) else None
    except Exception:
        return None


class ImuRecorder:
    """An IMU recorded for the Monitor: the imu_track.ImuTrack and the 3-D view's bookkeeping (the tracks kept, where the one being
    drawn started, the Keep previous tracks choice). Owned by the application (recorder_for), shared by every Monitor and the test."""

    def __init__(self, app, imu):
        self.app, self.imu = app, imu
        self.key, self.label = imu_key(imu), imu_label(imu)
        cal = cal_frame_of(imu)
        self.has_cal = cal is not None
        self.track = IT.ImuTrack(imu, cal_frame=cal, log=getattr(app, "log", None))
        self.kept = []                                                              # earlier tracks, full resolution, oldest first
        self.t0 = None                                                              # when the track being drawn started (None: all kept)
        self.keep = False

    @property
    def running(self):
        return bool(self.track.running)

    def start(self):
        if not self.track.running:
            self.track.start()

    def stop(self):
        if self.track.running:
            self.track.stop()

    def new_track(self, keep=None):
        """The track being drawn ends here: kept behind the next one (dimmer), or dropped - and the earlier ones with it."""
        keep = self.keep if keep is None else bool(keep)
        if keep:
            pts = self.track.track_since(self.t0)
            if len(pts) >= 2:
                self.kept.append(pts); self.kept = self.kept[-12:]
        else:
            self.kept = []
        self.t0 = self.track.hist.newest_t() or time.monotonic()

    def reset(self, keep=None):
        """Reset track and statistics (and the imu_zero test step): the velocity, position and g-force statistics start over; the track
        drawn so far is kept or dropped as Keep previous tracks says."""
        self.new_track(keep); self.track.reset()

    def clear_tracks(self, reset=False):
        """Clear tracks (and the imu_track_clear test step with reset=True): every track goes - the kept ones and the one being drawn;
        with reset the velocity, position and statistics start over as well."""
        self.kept = []
        self.t0 = self.track.hist.newest_t() or time.monotonic()
        if reset:
            self.track.reset()

    def points(self):
        return self.track.track_since(self.t0)


def recorder_for(app, imu, start=True):
    """The application's recorder of this IMU, made (and started) on first use; a rescan that made a new object for the same IMU
    replaces the recorder (the old recording stops)."""
    recs = app.__dict__.get("imu_recorders") if hasattr(app, "__dict__") else None
    if not isinstance(recs, dict):
        recs = {}; app.imu_recorders = recs
    key = imu_key(imu)
    rec = recs.get(key)
    if rec is not None and rec.imu is not imu:
        rec.stop(); rec = None
    if rec is None:
        rec = ImuRecorder(app, imu); recs[key] = rec
    if start:
        rec.start()
    return rec


def recorders(app, running_only=False):
    """Every recorder the application holds (running_only: those recording now)."""
    recs = app.__dict__.get("imu_recorders") if hasattr(app, "__dict__") else None
    out = list(recs.values()) if isinstance(recs, dict) else []
    return [r for r in out if r.running] if running_only else out


def stop_recorders(app):
    for r in recorders(app):
        try:
            r.stop()
        except Exception:
            pass


# ------------------------------------------------------------------------------------------------- the 3-D track
def _project(p):
    from .gui_sensors import _project as pr
    return pr(p)


class Track3D(tk.Canvas):
    """The position estimate as a path in the world frame (x forward, y right, z down), in the same oblique drafting projection as
    the Sensors page's box: +X to the right, +Z down the screen, +Y toward you as a short slant. Auto-scaled to the path; the newest
    point marked."""

    def __init__(self, parent, width=300, height=300):
        from .gui_sensors import CANVAS_BG
        super().__init__(parent, width=width, height=height, bg=CANVAS_BG, highlightthickness=1, highlightbackground=T.EDGE)

    def draw(self, points, title="", kept=()):
        """points: the track since the last clear; kept: earlier tracks (one list each), drawn dimmer behind it."""
        from .gui_sensors import AX_COLORS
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
            for p in IT.thin(k):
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
        for p in IT.thin(points):
            x, y, _ = _project(p); coords.extend((cx + x * scale, cy + y * scale))
        if len(coords) >= 4:
            self.create_line(*coords, fill="#3bc9db", width=2, smooth=False)
        x, y, _ = _project(points[-1]); px, py = cx + x * scale, cy + y * scale
        self.create_oval(px - 4, py - 4, px + 4, py + 4, fill="#ffa94d", outline="")
        self.create_text(8, h - 8, anchor="sw", text="scale: %.3g mm across   now x %+.2f  y %+.2f  z %+.2f mm" % (2000 * ext, 1000 * points[-1][0], 1000 * points[-1][1], 1000 * points[-1][2]),
                         fill="#8a949b", font=("TkFixedFont", 8))


# ------------------------------------------------------------------------------------------------- the panel
class MonitorPanel(ttk.Frame):
    STAT_COLS = (("now", "now"), ("min", "min"), ("max", "max"), ("mean", "average"))

    def __init__(self, parent, app, follow_active=False, close_cmd=None):
        super().__init__(parent)
        self.app = app
        self.follow_active = follow_active                      # the developer page: a motor tab picked here is the active motor everywhere, and the other way round
        self.sources = []                                       # [("motor", mo) | ("all", None) | ("imu", imu)], the tabs' order
        self.src = None
        self.rec = None                                         # the ImuRecorder of the IMU shown
        self.motor_vars = {}; self.imu_vars = {}                # signal name -> BooleanVar, sticky across the sources of a kind
        self.sel_motor = list(getattr(app, "DEFAULT_PLOTS", ()) or ()); self.sel_imu = list(IT.preset(DEFAULT_IMU_GROUP))
        self.group_motor = DEFAULT_MOTOR_GROUP; self.group_imu = DEFAULT_IMU_GROUP   # the group button pressed ("": All)
        self.plot_running = True; self.t_end_offset = 0.0; self.frozen_newest = None
        self._closed = False; self._syncing = False; self._motors_key = None; self._imus_seen = None; self._page_key = None
        self._units_shown = None; self.checks = {}; self._names_key = None; self._last_rescan = 0.0; self._last_sources = 0.0
        self.pending = None                                     # a selection to apply once its source is listed (apply_selection)
        self._build(close_cmd)
        self.refresh_sources()
        self.after(100, self._tick)

    # ------------------------------------------------------------------ building
    def _icon(self, name):
        try:
            return self.app._icon(name)
        except Exception:
            return None

    def _ibutton(self, parent, key, icon, text, cmd, style="TButton"):
        """An icon button with its caption underneath, as the Move page's (the icon and caption of a toggle change: _set_ibutton)."""
        f = ttk.Frame(parent)
        img = self._icon(icon)
        b = ttk.Button(f, image=img, text=("" if img else text), command=cmd, style=style, width=3 if img else 9)
        b.pack()
        lbl = ttk.Label(f, text=text, font=("TkDefaultFont", 7)); lbl.pack()
        self.ibuttons[key] = (b, lbl, img)
        return f

    def _set_ibutton(self, key, icon, text, style=None):
        b, lbl, _ = self.ibuttons[key]
        img = self._icon(icon)
        b.configure(image=img, text=("" if img else text)); lbl.configure(text=text)
        if style:
            b.configure(style=style)
        self.ibuttons[key] = (b, lbl, img)

    def _build(self, close_cmd):
        self.ibuttons = {}
        self.strip = ttk.Notebook(self, height=1); self.strip.pack(anchor="w", fill="x", pady=(0, 4))
        self.strip.bind("<<NotebookTabChanged>>", lambda e: self._on_tab())
        row = ttk.Frame(self); row.pack(anchor="w", fill="x")
        self._ibutton(row, "run", "pause", "Stop plot", self._toggle_plot).pack(side="left", padx=3)
        self.btn_run = self.ibuttons["run"][0]
        self._ibutton(row, "newest", "newest", "Newest", self._go_live).pack(side="left", padx=3)
        self._ibutton(row, "zoom_in", "zoom_in", "Zoom in", lambda: self._zoom(0.5)).pack(side="left", padx=3)
        self._ibutton(row, "zoom_out", "zoom_out", "Zoom out", lambda: self._zoom(2.0)).pack(side="left", padx=3)
        wf = ttk.Frame(row); wf.pack(side="left", padx=(6, 3))
        self.var_win = tk.DoubleVar(value=10.0)
        e = ttk.Entry(wf, textvariable=self.var_win, width=7, justify="center"); e.pack()
        e.bind("<Return>", lambda ev: self._window_changed())
        ttk.Label(wf, text="X window (s)", font=("TkDefaultFont", 7)).pack()
        self.var_live = tk.BooleanVar(value=True)
        self._ibutton(row, "clear", "clear", "Clear plots", lambda: self.set_plots([])).pack(side="left", padx=(10, 3))
        self._ibutton(row, "save", "save", "Save CSV", self._save_csv, "Green.TButton").pack(side="left", padx=3)
        self._ibutton(row, "cfg", "cfg", "Save Config", self._save_syscfg, "Green.TButton").pack(side="left", padx=(10, 3))
        self.btn_save_cfg = self.ibuttons["cfg"][0]
        self.row_save = row
        if close_cmd is not None:
            ttk.Button(row, text="Close", width=7, command=close_cmd).pack(side="right")
        self.lbl_status = ttk.Label(row, text="", foreground=MUTED); self.lbl_status.pack(side="right", padx=8)
        # the IMU's row: shown with an IMU source
        self.row_imu = ttk.Frame(self)
        self._ibutton(self.row_imu, "rec", "stop", "Stop recording", self._toggle_record, "Red.TButton").pack(side="left", padx=3)
        self.btn_rec = self.ibuttons["rec"][0]
        self._ibutton(self.row_imu, "reset", "center", "Reset track", self._reset).pack(side="left", padx=3)
        self._ibutton(self.row_imu, "rescan", "rescan", "Rescan IMUs", self._rescan).pack(side="left", padx=(10, 3))
        self.var_track3d = tk.BooleanVar(value=True)
        ttk.Checkbutton(self.row_imu, text="3-D track", variable=self.var_track3d, command=self._track_toggle).pack(side="left", padx=(10, 2))
        self.var_mode = tk.StringVar(value=TRACK_MODES[0])
        self.cmb_mode = ttk.Combobox(self.row_imu, textvariable=self.var_mode, state="readonly", width=24, values=TRACK_MODES)
        self.cmb_mode.set(TRACK_MODES[0]); self.cmb_mode.pack(side="left", padx=(2, 2))
        self.cmb_mode.bind("<<ComboboxSelected>>", lambda e: self._mode_changed())
        ttk.Label(self.row_imu, text="sampled at up to %d Hz; %d s kept" % (IT.RATE_HZ, IT.KEEP_S), foreground=MUTED).pack(side="left", padx=10)
        self.lbl_rec = ttk.Label(self.row_imu, text="", foreground=MUTED); self.lbl_rec.pack(side="left", padx=6)
        self._row_imu_shown = False
        self.lbl_values = ttk.Label(self, text="", font=("TkFixedFont", 9), justify="left"); self.lbl_values.pack(anchor="w", pady=(4, 2))
        # the body: the signal list | the chart (and the 3-D track beside it for an IMU)
        body = ttk.Frame(self); body.pack(fill="both", expand=True)
        left = ttk.Frame(body, width=300); left.pack(side="left", fill="y"); left.pack_propagate(False)
        srow = ttk.Frame(left); srow.pack(fill="x", padx=4)
        ttk.Label(srow, text="Search").pack(side="left")
        self.var_q = tk.StringVar()
        sent = ttk.Entry(srow, textvariable=self.var_q, width=16); sent.pack(side="left", padx=4, fill="x", expand=True)
        sent.bind("<Escape>", lambda e: self.var_q.set(""))
        self.var_q.trace_add("write", lambda *a: self._fill_signals())
        self.lbl_count = ttk.Label(srow, text="", foreground=MUTED); self.lbl_count.pack(side="left")
        self.groups = ttk.Frame(left); self.groups.pack(fill="x", padx=4, pady=(4, 2))        # the group buttons, per source kind
        self.group_buttons = {}
        self.var_raw = tk.BooleanVar(value=False)
        self.canvas = tk.Canvas(left, highlightthickness=0, width=300, bg=T.BG)
        sb = ttk.Scrollbar(left, orient="vertical", command=self.canvas.yview); self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = ttk.Frame(self.canvas)
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win, width=e.width))
        def _wheel(e, c=self.canvas):
            try:
                if not c.winfo_exists():
                    return
                if getattr(e, "num", None) == 4:
                    c.yview_scroll(-1, "units")
                elif getattr(e, "num", None) == 5:
                    c.yview_scroll(1, "units")
                elif getattr(e, "delta", 0):
                    c.yview_scroll(-1 * (e.delta // 120), "units")
            except tk.TclError:
                pass
        for w in (self.canvas, self.inner):
            for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                w.bind(ev, _wheel)
        from .gui import TimeChart
        self.split = tk.PanedWindow(body, orient="horizontal", sashwidth=8, sashrelief="raised", bd=0); self.split.pack(side="left", fill="both", expand=True, padx=(6, 0))
        mid = ttk.Frame(self.split)
        self.chart = TimeChart(mid, width=700, height=360); self.chart.set_names(self.sel_motor)
        self.chart.pack(fill="both", expand=True)
        self.xscroll = ttk.Scrollbar(mid, orient="horizontal", command=self._xscroll); self.xscroll.pack(fill="x")
        self.split.add(mid, minsize=300, stretch="always")
        self.right = ttk.Frame(self.split); self._right_shown = False
        self.track3d = Track3D(self.right, width=300, height=300); self.track3d.pack(fill="both", expand=True)
        trow = ttk.Frame(self.right); trow.pack(fill="x", pady=(4, 0))
        self.var_keep = tk.BooleanVar(value=False)
        ttk.Checkbutton(trow, text="Keep previous tracks", variable=self.var_keep, command=self._keep_changed).pack(side="left")
        ttk.Button(trow, text="Clear tracks", width=11, command=self.clear_tracks).pack(side="left", padx=(8, 0))
        lrow = ttk.Frame(self.right); lrow.pack(fill="x", pady=(2, 0))
        ttk.Label(lrow, text="Lever (mm) x").pack(side="left")
        self.v_lever = [tk.StringVar(value="%g" % (1000 * v)) for v in IT.LEVER_DEFAULT]
        for i, lab in enumerate(("", "y", "z")):
            if lab:
                ttk.Label(lrow, text=lab).pack(side="left", padx=(4, 0))
            e = ttk.Entry(lrow, textvariable=self.v_lever[i], width=6); e.pack(side="left", padx=2)
            e.bind("<Return>", lambda ev: self._lever_changed()); e.bind("<FocusOut>", lambda ev: self._lever_changed())
        ttk.Label(lrow, text="(arm mode)", foreground=MUTED).pack(side="left", padx=(4, 0))
        # the g-force table: shown for an IMU while a g-force channel is ticked
        bottom = ttk.Frame(self); self.bottom = bottom; self._bottom_shown = False
        self.stat_labels = {}
        from .gui_sensors import AX_COLORS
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

    # ------------------------------------------------------------------ the sources
    @property
    def kind(self):
        return self.src[0] if self.src else None

    @property
    def is_imu(self):
        return self.kind == "imu"

    @property
    def selected(self):
        return self.sel_imu if self.is_imu else self.sel_motor

    @property
    def imu(self):
        return self.src[1] if self.is_imu else None

    @property
    def track(self):
        return self.rec.track if (self.is_imu and self.rec is not None) else None

    @staticmethod
    def motor_label(mo):
        return mo["cfg"].label() if mo.get("cfg") else "node %d" % mo.get("node", 0)

    @staticmethod
    def source_id(src):
        """The source as the selection names it: "motor:<id>", "all" or "imu:<key>"."""
        kind, obj = src
        if kind == "motor":
            cfg = obj.get("cfg")
            return "motor:%s" % (cfg.id if cfg is not None and getattr(cfg, "id", "") else "node %d" % obj.get("node", 0))
        if kind == "imu":
            return "imu:%s" % imu_key(obj)
        return "all"

    def source_label(self, src=None):
        src = src or self.src
        if not src:
            return ""
        kind, obj = src
        return self.motor_label(obj) if kind == "motor" else ("All motors" if kind == "all" else imu_label(obj))

    def _sensors_page(self):
        try:
            from . import config_pages as CP
            return self.app.page_widgets.get(CP.PAGE["sensors"])
        except Exception:
            return None

    def _imus(self):
        page = self._sensors_page()
        imus = list(getattr(page, "imus", []) or []) if page is not None else []
        if not imus:
            try:
                imus = S.find_imus(getattr(self.app, "motors", []) or [])
            except Exception:
                imus = []
        return imus

    def refresh(self):
        """The panel is shown (or Rescan): the Sensors page lists its IMUs again when the motors changed since it last looked, then
        the tabs follow."""
        page = self._sensors_page()
        key = tuple(id(mo["master"]) for mo in (getattr(self.app, "motors", []) or []))
        if page is not None and (key != self._page_key or not getattr(page, "imus", [])):
            self._page_key = key
            try:
                page.refresh()
            except Exception as e:
                self.app.log("monitor: IMU list: %s" % e)
        self.refresh_sources()

    def _rescan(self):
        page = self._sensors_page()
        if page is not None:
            try:
                page.refresh()
            except Exception as e:
                self.app.log("monitor: IMU rescan: %s" % e)
        self.refresh_sources()

    def refresh_sources(self):
        """The tabs: the motors, All motors (with more than one), the IMUs. The source shown stays if it is still there."""
        motors = list(getattr(self.app, "motors", []) or [])
        imus = self._imus()
        srcs = [("motor", mo) for mo in motors]
        if len(motors) > 1:
            srcs.append(("all", None))
        srcs.extend(("imu", i) for i in imus)
        self._motors_key = tuple(id(mo["master"]) for mo in motors); self._imus_seen = tuple(id(i) for i in imus)
        ids = [self.source_id(s) for s in srcs]
        if ids == [self.source_id(s) for s in self.sources] and all(a[1] is b[1] for a, b in zip(srcs, self.sources)):
            return
        self._syncing = True
        try:
            for t in self.strip.tabs():
                self.strip.forget(t)
            for s in srcs:
                self.strip.add(ttk.Frame(self.strip), text=self.source_label(s))
        finally:
            self._syncing = False
        self.sources = srcs
        if not srcs:
            self.src = None; self.rec = None; self._fill_signals(); self._show_imu_widgets(False)
            self.lbl_status.configure(text="no source: connect motors (Configure > Connection) or an IMU (Configure > Sensors)", foreground=MUTED)
            self.chart.delete("all"); return
        idx = None
        if self.pending:
            idx = next((k for k, s in enumerate(srcs) if self.source_id(s) == self.pending.get("source")), None)
            if idx is not None:
                sel, self.pending = self.pending, None
                self._show(idx, from_app=True); self._apply_rest(sel); return
        if self.src is not None:
            idx = next((k for k, s in enumerate(srcs) if self.source_id(s) == self.source_id(self.src)), None)
        if idx is None and self.follow_active and motors:
            idx = next((k for k, mo in enumerate(motors) if mo["master"] is getattr(self.app, "master_", None)), 0)
        self._show(idx or 0, from_app=True)

    def _on_tab(self):
        if self._syncing or not self.sources:
            return
        try:
            idx = self.strip.index(self.strip.select())
        except Exception:
            return
        if isinstance(idx, int) and 0 <= idx < len(self.sources):
            self._show(idx)

    def _show(self, idx, from_app=False):
        """Show the source of tab idx: the list, the chart and the IMU widgets follow. from_app: the active motor changed elsewhere
        (or the tabs were rebuilt) - the tab is selected here, and the active motor is not touched."""
        if not (0 <= idx < len(self.sources)):
            return
        src = self.sources[idx]
        try:
            if self.strip.index(self.strip.select()) != idx:
                self._syncing = True
                try:
                    self.strip.select(idx)
                finally:
                    self._syncing = False
        except Exception:
            pass
        same = self.src is not None and src[0] == self.src[0] and src[1] is self.src[1]
        self.src = src
        if src[0] == "imu":
            new = self.rec is None or self.rec.imu is not src[1]
            self.rec = recorder_for(self.app, src[1])
            if new:
                self.app.log("monitor: recording the IMU %s%s" % (self.rec.label, "" if self.rec.has_cal else " (no accelerometer calibration frame on record: the calibrated attitude equals the raw one)"))
            self.rec.track.set_mode(self._mode()); self.rec.track.set_lever(self._lever()); self.var_keep.set(bool(self.rec.keep))
            self._rec_button()
        else:
            self.rec = None
        self._show_imu_widgets(src[0] == "imu")
        if not same:
            self.frozen_newest = None; self.t_end_offset = 0.0; self.var_live.set(True)
            self._fill_signals(); self._changed()
        if self.follow_active and src[0] == "motor" and not from_app:
            try:
                self.app._motor_chosen = True
                if src[1]["master"] is not getattr(self.app, "master_", None):
                    self.app.node_tabs.select(idx)
            except Exception:
                pass
        self._redraw()

    def active_motor_changed(self, idx):
        """The application's active motor changed (the developer page follows it; All motors and an IMU stay put)."""
        if self.kind == "motor" and 0 <= idx < len(self.sources) and self.sources[idx][0] == "motor":
            self._show(idx, from_app=True)

    def show_imu(self, imu):
        """The Sensors page's Monitor button (and a test's selection): this IMU's tab."""
        idx = next((k for k, s in enumerate(self.sources) if s[0] == "imu" and (s[1] is imu or imu_key(s[1]) == imu_key(imu))), None)
        if idx is None:
            self.refresh_sources()
            idx = next((k for k, s in enumerate(self.sources) if s[0] == "imu" and imu_key(s[1]) == imu_key(imu)), None)
        if idx is not None:
            self._show(idx, from_app=True)
        return idx is not None

    def _show_imu_widgets(self, on):
        if on and not self._row_imu_shown:
            self.row_imu.pack(anchor="w", fill="x", pady=(4, 0), after=self.row_save)
        elif not on and self._row_imu_shown:
            self.row_imu.pack_forget()
        self._row_imu_shown = bool(on)
        want_right = bool(on and self.var_track3d.get())
        if want_right and not self._right_shown:
            self.split.add(self.right, minsize=220, stretch="never", width=320)
        elif not want_right and self._right_shown:
            self.split.forget(self.right)
        self._right_shown = want_right
        self._show_stats(bool(on and any(k.startswith(("g_", "gl_")) for k in self.sel_imu)))

    # ------------------------------------------------------------------ the signal list
    def units(self):
        """The Settings page's units, as the application holds them (the Units button toggles them): angle deg / rad, length mm / in."""
        return {"angle": getattr(self.app, "units", "deg") or "deg", "length": getattr(self.app, "units_linear", "mm") or "mm"}

    def _drive(self):
        kind, obj = self.src or (None, None)
        if kind == "motor":
            m = obj["master"]
            return getattr(m, "drive_kind", None) or getattr(m, "motor_type", "rotary")
        if kind == "all":
            return getattr(getattr(self.app, "master_", None), "motor_type", "rotary") or "rotary"
        return "rotary"

    def _motor_names(self):
        kind, obj = self.src or (None, None)
        mos = [obj] if kind == "motor" else (list(getattr(self.app, "motors", []) or []) if kind == "all" else [])
        names = set()
        for mo in mos:
            m = mo["master"]
            names.update(getattr(m, "hist", {}).keys()); names.update(getattr(m, "telemetry", {}).keys())
        return names

    def register_signals(self, names):
        """New telemetry fields (sticky, in every motor's list); the list is rebuilt when one appears."""
        new = [k for k in names if k not in self.motor_vars]
        for k in new:
            self.motor_vars[k] = tk.BooleanVar(value=k in self.sel_motor)
        return bool(new)

    def _group_buttons(self):
        for w in self.groups.winfo_children():
            w.destroy()
        self.group_buttons = {}
        names = [g for g, _ in IMU_GROUPS] if self.is_imu else list(MOTOR_GROUPS)
        cur = self.group_imu if self.is_imu else self.group_motor
        cols = 3
        for i, g in enumerate(names + ["All"]):
            key = "" if g == "All" else g
            b = ttk.Button(self.groups, text=g, width=10, command=lambda k=key: self.set_group(k))
            b.grid(row=i // cols, column=i % cols, sticky="ew", padx=1, pady=1)
            if key == cur:
                b.state(["pressed"]) if hasattr(b, "state") else None
            self.group_buttons[key] = b
        if not self.is_imu:
            ttk.Checkbutton(self.groups, text="raw names", variable=self.var_raw, command=self._fill_signals).grid(row=(len(names) + 1) // cols + 1, column=0, columnspan=2, sticky="w", pady=(2, 0))

    def set_group(self, group, tick=True):
        """A group button: the list shows that group's signals of this source ("": every one), and the group's usual set is ticked
        (a motor's preset of the same name when there is one; an IMU group's channels)."""
        if self.is_imu:
            self.group_imu = group
            if tick and group:
                want = IT.preset(group) or [n for n in IT.NAMES if n.startswith(dict(IMU_GROUPS).get(group, ()))]
                self.set_plots(want)
        else:
            self.group_motor = group
            if tick and group:
                want = SIG.preset(group, self.motor_vars) if group in SIG.PRESETS else [n for n in self.motor_vars if SIG.describe(n, self._drive())["category"] == group and SIG.describe(n, self._drive())["applies"]]
                if want:
                    self.set_plots(want)
        self._fill_signals()

    def _fill_signals(self):
        for w in self.inner.winfo_children():
            w.destroy()
        self.checks = {}
        q = self.var_q.get() if getattr(self, "var_q", None) is not None else ""
        self._group_buttons()
        if self.src is None:
            self.lbl_count.configure(text=""); return
        shown = 0
        if self.is_imu:
            units = self.units(); prefixes = dict(IMU_GROUPS).get(self.group_imu, None) if self.group_imu else None
            total = 0
            for group, items in IT.catalog().items():
                items = [d for d in items if (prefixes is None or d["name"].startswith(prefixes))]
                total += len(items)
                items = [d for d in items if matches(q, d["label"] + " " + d["name"] + " " + group)]
                if not items:
                    continue
                lf = ttk.LabelFrame(self.inner, text=group, padding=(6, 2)); lf.pack(fill="x", padx=4, pady=2)
                for d in items:
                    v = self.imu_vars.setdefault(d["name"], tk.BooleanVar(value=d["name"] in self.sel_imu))
                    cb = ttk.Checkbutton(lf, text="%s [%s]" % (d["label"], IT.unit_of(d["name"], units)), variable=v, command=self._changed); cb.pack(anchor="w")
                    self.checks[d["name"]] = cb; shown += 1
            self._units_shown = dict(units)
            self.lbl_count.configure(text=("%d of %d" % (shown, total)) if q else "%d channels" % shown)
        else:
            self.register_signals(self._motor_names())
            drive = self._drive(); raw = bool(self.var_raw.get())
            cat = SIG.catalog(self.motor_vars.keys(), drive, q)
            if self.group_motor:
                cat = {c: g for c, g in cat.items() if c == self.group_motor}
            total = sum(len(v) for c, g in SIG.catalog(self.motor_vars.keys(), drive).items() if not self.group_motor or c == self.group_motor for v in g.values())
            for c, groups in cat.items():
                box = ttk.LabelFrame(self.inner, text=c, padding=(6, 2)); box.pack(fill="x", padx=4, pady=2)
                for g, items in groups.items():
                    ttk.Label(box, text=g, foreground=MUTED, font=("TkDefaultFont", 9, "bold")).pack(anchor="w", pady=(4, 0))
                    for d in items:
                        text = d["name"] if raw else d["label"] + (("  [%s]" % d["unit"]) if d["unit"] else "")
                        cb = ttk.Checkbutton(box, text=text, variable=self.motor_vars[d["name"]], command=self._changed); cb.pack(anchor="w", padx=(8, 0))
                        self._tip(cb, d["label"] if raw else d["name"]); self.checks[d["name"]] = cb; shown += 1
            self.lbl_count.configure(text=("%d of %d" % (shown, total)) if q else "%d signals, %s drive" % (shown, drive))
            self._names_key = frozenset(self.motor_vars)
        if not shown:
            ttk.Label(self.inner, text="No signals match.", foreground=MUTED).pack(anchor="w", padx=8, pady=8)

    def _tip(self, widget, text):
        """The raw field name as a tooltip (the plain name when raw names are shown)."""
        def show(e):
            try:
                t = tk.Toplevel(widget); t.overrideredirect(True); t.geometry("+%d+%d" % (e.x_root + 12, e.y_root + 12))
                ttk.Label(t, text=text, relief="solid", borderwidth=1, padding=3).pack(); widget._tip = t
            except Exception:
                pass
        def hide(e):
            t = getattr(widget, "_tip", None)
            if t is not None:
                try:
                    t.destroy()
                except Exception:
                    pass
                widget._tip = None
        widget.bind("<Enter>", show); widget.bind("<Leave>", hide)

    def _apply_units(self):
        """The units changed: the IMU captions, the chart's band labels and the next CSV follow."""
        units = self.units()
        if units == self._units_shown or not self.is_imu:
            return
        self._units_shown = dict(units)
        for name, cb in self.checks.items():
            cb.configure(text="%s [%s]" % (IT.describe(name)["label"], IT.unit_of(name, units)))

    def _changed(self):
        if self.is_imu:
            self.sel_imu = [k for k in IT.NAMES if k in self.imu_vars and self.imu_vars[k].get()]
            self._show_stats(any(k.startswith(("g_", "gl_")) for k in self.sel_imu))
        else:
            self.sel_motor = [k for k in sorted(self.motor_vars) if self.motor_vars[k].get()]
        self.chart.set_names(self.selected)

    def set_plots(self, names):
        """Tick exactly these signals of the source shown (a motor signal not seen yet is registered: the default set before telemetry)."""
        names = list(names)
        if self.is_imu:
            for k, v in self.imu_vars.items():
                v.set(k in names)
            for k in names:
                if k in IT.NAMES and k not in self.imu_vars:
                    self.imu_vars[k] = tk.BooleanVar(value=True)
        else:
            for k in names:
                if k not in self.motor_vars:
                    self.motor_vars[k] = tk.BooleanVar(value=False)
            for k, v in self.motor_vars.items():
                v.set(k in names)
        self._changed()

    def _show_stats(self, on):
        """The g-force table appears with the g-force channels of an IMU and goes when none is plotted."""
        if on and not self._bottom_shown:
            self.bottom.pack(fill="x", pady=(6, 0))
        elif not on and self._bottom_shown:
            self.bottom.pack_forget()
        self._bottom_shown = bool(on)

    # ------------------------------------------------------------------ the IMU's controls
    def _rec_button(self):
        on = self.rec is not None and self.rec.running
        self._set_ibutton("rec", "stop" if on else "record", "Stop recording" if on else "Start recording", "Red.TButton" if on else "Green.TButton")

    def _toggle_record(self):
        if self.rec is None:
            return
        if self.rec.running:
            self.rec.stop()
        else:
            self.rec.start()
        self._rec_button()

    def _reset(self):
        if self.rec is not None:
            self.rec.keep = bool(self.var_keep.get()); self.rec.reset(); self.frozen_newest = None
            self.lbl_since.configure(text="hold the IMU still for half a second: the bias is being measured")

    def clear_tracks(self, reset=False):
        if self.rec is not None:
            self.rec.clear_tracks(reset)
        self.track3d.draw([], kept=())

    def _keep_changed(self):
        if self.rec is not None:
            self.rec.keep = bool(self.var_keep.get())

    def _mode(self):
        return (self.var_mode.get() or "shaker").split(" ")[0]

    def _mode_changed(self):
        if self.rec is not None:
            self.rec.track.set_mode(self._mode()); self._lever_changed()

    def _lever(self):
        out = []
        for v in self.v_lever:
            try:
                out.append(float(v.get()) / 1000.0)
            except (ValueError, tk.TclError):
                out.append(0.0)
        return out

    def _lever_changed(self):
        if self.rec is not None and self.rec.track.lever != self._lever():
            self.rec.track.set_lever(self._lever())

    def _track_toggle(self):
        self._show_imu_widgets(self.is_imu)

    # ------------------------------------------------------------------ the selection (the system configuration, a test)
    def selection(self):
        """The Monitor's choices as the system configuration and a test carry them."""
        if self.src is None:
            return {}
        d = {"source": self.source_id(self.src), "signals": list(self.selected), "group": self.group_imu if self.is_imu else self.group_motor}
        try:
            d["window_s"] = float(self.var_win.get())
        except (ValueError, tk.TclError):
            pass
        if self.is_imu:
            d["track_mode"] = self._mode(); d["lever_mm"] = [round(1000 * v, 3) for v in self._lever()]; d["keep_tracks"] = bool(self.var_keep.get()); d["track_3d"] = bool(self.var_track3d.get())
        return d

    def apply_selection(self, d):
        """Show what a selection names; a source not listed yet (a motor before it connects) is applied when it appears."""
        if not d or not isinstance(d, dict):
            return False
        idx = next((k for k, s in enumerate(self.sources) if self.source_id(s) == d.get("source")), None)
        if idx is None:
            self.pending = dict(d); return False
        self._show(idx, from_app=True); self._apply_rest(d); return True

    def _apply_rest(self, d):
        try:
            if d.get("window_s"):
                self.var_win.set(max(0.05, min(IT.KEEP_S, float(d["window_s"]))))
        except (ValueError, TypeError, tk.TclError):
            pass
        if self.is_imu:
            mode = str(d.get("track_mode", "") or "")
            for m in TRACK_MODES:
                if m.startswith(mode):
                    self.cmb_mode.set(m); self.var_mode.set(m)
            lever = d.get("lever_mm")
            if isinstance(lever, (list, tuple)) and len(lever) == 3:
                for v, x in zip(self.v_lever, lever):
                    v.set("%g" % float(x))
            if "keep_tracks" in d:
                self.var_keep.set(bool(d["keep_tracks"])); self._keep_changed()
            if "track_3d" in d:
                self.var_track3d.set(bool(d["track_3d"]))
            self._mode_changed(); self._track_toggle()
        group = d.get("group")
        if isinstance(group, str):
            self.set_group(group, tick=False)
        sig = d.get("signals")
        if isinstance(sig, (list, tuple)):
            self.set_plots([str(s) for s in sig])
        self._redraw()

    def describe_selection(self, d=None):
        """One line for a selection (the test editor, the log)."""
        d = self.selection() if d is None else d
        if not d:
            return "nothing selected"
        src = d.get("source", "")
        label = next((self.source_label(s) for s in self.sources if self.source_id(s) == src), src)
        sig = d.get("signals") or []
        return "%s: %s%s" % (label, ", ".join(sig[:6]) + (" ..." if len(sig) > 6 else "") or "no signals", (", %g s window" % d["window_s"]) if d.get("window_s") else "")

    def _save_syscfg(self):
        """Save System Config here: the Monitor's selection goes into the configuration, then the whole configuration is written."""
        cfg = getattr(self.app, "syscfg", None)
        if cfg is not None and hasattr(cfg, "monitor"):
            cfg.monitor = self.selection()
        if not getattr(self.app, "motors", None):
            self.lbl_status.configure(text="no motors selected: no system configuration to save", foreground=MUTED); return
        self.app._save_syscfg()

    # ------------------------------------------------------------------ the plot
    def _window_changed(self):
        try:
            float(self.var_win.get())
        except (ValueError, tk.TclError):
            self.var_win.set(10.0)
        self._redraw()

    def _toggle_plot(self):
        """Stop freezes the display (the recording goes on); the scrollbar then pans through everything kept. Run returns to the live edge."""
        self.plot_running = not self.plot_running
        self.chart.stopped = not self.plot_running
        self._set_ibutton("run", "pause" if self.plot_running else "play", "Stop plot" if self.plot_running else "Run plot")
        if self.plot_running:
            self.frozen_newest = None; self._go_live()
        else:
            self.frozen_newest = self._newest(); self._redraw()

    def _go_live(self):
        self.var_live.set(True); self.t_end_offset = 0.0; self._redraw()

    def _zoom(self, factor):
        try:
            win = float(self.var_win.get())
        except (ValueError, tk.TclError):
            win = 10.0
        self.var_win.set(round(max(0.05, min(IT.KEEP_S, win * factor)), 3)); self._redraw()

    def _master(self):
        kind, obj = self.src or (None, None)
        if kind == "motor":
            return obj["master"]
        if kind == "all":
            return getattr(self.app, "master_", None)
        return None

    def _newest(self):
        if self.is_imu:
            return self.rec.track.hist.newest_t() if self.rec is not None else None
        m = self._master()
        ht = getattr(m, "hist_t", None)
        return ht[-1] if ht else None

    def _span(self):
        if self.is_imu:
            return max(self.rec.track.history_span_s(), 1e-6) if self.rec is not None else 1e-6
        m = self._master()
        return max(m.history_span_s(), 1e-6) if m is not None and getattr(m, "running", False) else 1e-6

    def _xscroll(self, *args):
        span = self._span()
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
        kind, obj = self.src or (None, None)
        if kind is None:
            self.chart.delete("all"); return
        try:
            win = max(0.05, float(self.var_win.get()))
        except (ValueError, tk.TclError):
            win = 10.0
        if self.var_live.get() and self.plot_running:
            self.t_end_offset = 0.0
        offset = self.t_end_offset
        newest = self._newest()
        if not self.plot_running and self.frozen_newest is not None and newest is not None:
            offset += max(0.0, newest - self.frozen_newest)                   # the recording keeps going; the frozen view stays still
        if kind == "imu":
            if self.rec is None:
                self.chart.delete("all"); return
            if self.chart.names != self.sel_imu:
                self.chart.set_names(self.sel_imu)
            units = self.units()
            t_rel, series = self.rec.track.history_window(self.sel_imu, offset, win, units=units)
            self.chart.display_names = {k: "%s [%s]" % (IT.describe(k)["label"], IT.unit_of(k, units)) for k in self.sel_imu}
            self.chart.draw(t_rel, series, win, offset)
        elif kind == "all":
            # every motor's selected signals, overlaid by name: one band per (motor, signal), each series on its own clock
            names, series, disp = [], {}, {}
            for mo in getattr(self.app, "motors", []) or []:
                mm = mo["master"]
                if not getattr(mm, "running", False):
                    continue
                lab = self.motor_label(mo)
                wanted = [k for k in self.sel_motor if k in mm.hist or k in mm.telemetry]
                tr, ser = mm.history_window(wanted, offset, win)
                for k in wanted:
                    key = "%s: %s" % (lab, k)
                    names.append(key)
                    series[key] = (tr, [self.app._disp_value_for(mm, k, v) for v in ser.get(k, [])])
                    disp[key] = "%s  %s" % (lab, self.app._disp_name_for(mm, k))
            if self.chart.names != names:
                self.chart.set_names(names)
            self.chart.display_names = disp
            self.chart.draw([], series, win, offset)
        else:
            m = obj["master"]
            if not getattr(m, "running", False):
                self.chart.delete("all"); self.lbl_status.configure(text="%s is not running" % self.motor_label(obj), foreground=MUTED); return
            if self.chart.names != self.sel_motor:
                self.chart.set_names(self.sel_motor)
            t_rel, series = m.history_window(self.sel_motor, offset, win)
            series = {k: [self.app._disp_value_for(m, k, v) for v in vals] for k, vals in series.items()}
            self.chart.display_names = {k: self.app._disp_name_for(m, k) for k in self.sel_motor}
            self.chart.draw(t_rel, series, win, offset)
        span = self._span()
        if span > win:
            lo = (span - win - self.t_end_offset) / span; self.xscroll.set(lo, lo + win / span)
        else:
            self.xscroll.set(0.0, 1.0)

    def _values_line(self):
        kind, obj = self.src or (None, None)
        if kind == "motor":
            m = obj["master"]; t = getattr(m, "telemetry", {}) or {}
            return "   ".join("%s = %s" % (self.app._disp_name_for(m, k), ("%.4f" % self.app._disp_value_for(m, k, t[k])) if isinstance(t.get(k), float) else str(t.get(k, "-"))) for k in self.sel_motor)
        if kind == "imu" and self.rec is not None and self.sel_imu:
            units = self.units(); last = self.rec.track.hist.last(self.sel_imu)
            return "   ".join("%s = %s" % (IT.describe(k)["label"], ("%.4f %s" % (last[k] * IT.factor_of(k, units), IT.unit_of(k, units))) if last[k] == last[k] else "-") for k in self.sel_imu)
        return ""

    def _tick(self):
        if self._closed:
            return
        period = 100
        try:
            if self.winfo_ismapped():
                now = time.monotonic()
                if now - self._last_sources > 1.0:
                    self._last_sources = now
                    motors = getattr(self.app, "motors", []) or []
                    page = self._sensors_page()
                    imus = tuple(id(i) for i in (getattr(page, "imus", []) or [])) if page is not None else self._imus_seen
                    if tuple(id(mo["master"]) for mo in motors) != self._motors_key:
                        self.refresh()                                        # the motors changed: the Sensors page lists their IMUs again
                    elif imus != self._imus_seen and imus:
                        self.refresh_sources()
                    elif not any(s[0] == "imu" for s in self.sources) and now - self._last_rescan > 3.0:
                        self._last_rescan = now; self.refresh()
                kind = self.kind
                if kind in ("motor", "all"):
                    period = 50
                    if self.register_signals(self._motor_names()):
                        self._fill_signals()
                elif kind == "imu":
                    self._apply_units()
                self._redraw()
                self.lbl_values.configure(text=self._values_line())
                if kind == "imu" and self.rec is not None:
                    tr = self.rec.track
                    if self._bottom_shown:
                        tab = tr.stat_table()
                        for key in ("g", "gl"):
                            for ax, _ in IT.STAT_AXES:
                                st = tab[key][ax]
                                for col, _ in self.STAT_COLS:
                                    v = st[col]
                                    self.stat_labels[(key, ax, col)].configure(text=("%+.3f" % v) if v == v else "-")
                    if self._right_shown:
                        self.track3d.draw(self.rec.points(), kept=self.rec.kept)
                    if tr.reset_t is not None:
                        since = time.monotonic() - tr.reset_t
                        self.lbl_since.configure(text="statistics since Reset, %.0f s ago\n%d samples kept, %.1f s\nvelocity and position: %s" % (since, tr.samples, tr.history_span_s(),
                                                 "the lever turned by the attitude (arm)" if tr.mode == "arm" else ("held, the IMU is still" if tr.still else ("leaky (shaker)" if tr.mode == "shaker" else "integrated: they drift"))))
                    st = ("recording" if tr.running else "stopped") + (", streaming" if tr.ok else ", NO DATA") + (", still" if tr.still else ", moving") + ((" - " + tr.error) if tr.error and not tr.ok else "")
                    self.lbl_rec.configure(text=st, foreground=OK if tr.ok else BAD)
                    self.lbl_status.configure(text="%d channel(s)" % len(self.sel_imu), foreground=MUTED)
                elif kind in ("motor", "all"):
                    m = self._master()
                    if m is not None and getattr(m, "running", False):
                        self.lbl_status.configure(text="%s: %d signal(s); 400 Hz, drawn at 20 Hz, 120 s kept" % (self.source_label(), len(self.sel_motor)), foreground=MUTED)
        except Exception as e:
            try:
                self.lbl_status.configure(text="monitor: %s" % e, foreground=BAD)
            except Exception:
                pass
        finally:
            self.after(period, self._tick)

    def _save_csv(self):
        from tkinter import filedialog
        kind, obj = self.src or (None, None)
        if kind == "imu" and self.rec is not None:
            tr = self.rec.track; units = self.units()
            path = filedialog.asksaveasfilename(defaultextension=".csv", initialdir=self.app._data_dir("monitor_data"), initialfile="axondrive_imu_%s.csv" % time.strftime("%Y%m%d_%H%M%S"))
            if not path:
                return
            def work():
                n = tr.save_history_csv(path, units=units)
                self.app.ui_call(lambda: self.app.log("saved %d IMU samples (%.1f s) to %s" % (n, tr.history_span_s(), path)))
                self.app.ui_call(lambda: self.app._saved_note(self.row_save, path))
        elif kind in ("motor", "all"):
            m = self._master()
            if m is None or not getattr(m, "running", False):
                return
            path = filedialog.asksaveasfilename(defaultextension=".csv", initialdir=self.app._data_dir("monitor_data"), initialfile="axondrive_%s.csv" % time.strftime("%Y%m%d_%H%M%S"))
            if not path:
                return
            def work():
                from . import axon_defs as D
                n = m.save_history_csv(path)
                self.app.ui_call(lambda: self.app.log("saved %d samples (%.1f s at 400 Hz) to %s (angles in radians, absolute; the display conversion is not applied to the CSV)" % (n, n * D.CYCLE_PERIOD_S, path)))
                self.app.ui_call(lambda: self.app._saved_note(self.row_save, path))
        else:
            return
        threading.Thread(target=work, daemon=True).start()

    def close(self):
        """The window closes: the panel stops drawing; the recordings belong to the application and go on."""
        self._closed = True
