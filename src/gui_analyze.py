"""The Analyze window (0.8.81): the step-response analysis of a test run - the figures imu_analysis measured on the IMU over every
step move (rise time, time to the peak, overshoot, settling time, ripple, peak, final value), their max / min / mean, the pass / fail
criteria, what they say about the PD gains (damping ratio, natural frequency, the Kd / Kp ratio from the second-order fit), and the
IMU channel plotted over the run with the steps marked. It reads the result files the tests write (results/<stem>.json) and the IMU
log beside them (test_results/<run>/<run>_imu_monitor_<NNN>.csv; imu_data/<stem>.csv before 0.8.97); nothing here touches a motor. Opened beside the application window, like the Monitor."""
import json
import math
import os
import tkinter as tk
from tkinter import filedialog, ttk

from . import analysis as AN
from . import imu_analysis as IA
from . import repeatability as RP
from . import theme as T
from .testplan import results_dir

MUTED, OK, BAD = T.MUTED, T.OK, T.BAD
COLS = (("step", "Step", 50), ("channel", "Channel", 90), ("rise_s", "Rise 10-90 % (s)", 110), ("peak_s", "To peak (s)", 90), ("overshoot_pct", "Overshoot (%)", 100),
        ("settle_s", "Settle 2 % (s)", 100), ("sse_deg", "Ripple (deg)", 90), ("peak_deg", "Peak (deg)", 90), ("final_deg", "Final (deg)", 90), ("change_deg", "Change (deg)", 90))


def list_results(limit=200):
    """[(path, label)] of the result files, newest first."""
    d = results_dir()
    try:
        names = []
        for n in os.listdir(d):                                                   # 0.8.97: one folder per run, the report inside; older reports flat
            p = os.path.join(d, n)
            if n.endswith(".json"):
                names.append(n)
            elif os.path.isdir(p):
                names.extend(os.path.join(n, m) for m in os.listdir(p) if m.endswith("_report_%s.json" % n.rsplit("_", 1)[-1]) or (m.endswith(".json") and "_report_" in m))
    except OSError:
        return []
    names.sort(reverse=True)
    out = []
    for n in names[:limit]:
        p = os.path.join(d, n)
        try:
            with open(p) as fh:
                r = json.load(fh)
            out.append((p, "%s  %s  %s" % (r.get("started", n[:15]), r.get("test_id", ""), r.get("outcome", ""))))
        except Exception:
            out.append((p, n))
    return out


def imu_log_for(result_path):
    """The IMU log written for this run, if there is one: test_results/<run>_imu_<NNN>.csv beside a 0.8.97 report
    (<run>_report_<NNN>.json), or imu_data/<stem>.csv beside an older one."""
    stem = os.path.splitext(os.path.basename(result_path))[0]
    if "_report_" in stem:
        p = os.path.join(os.path.dirname(result_path), stem.replace("_report_", "_imu_monitor_") + ".csv")
        return p if os.path.exists(p) else None
    folder = os.path.join(os.path.dirname(os.path.dirname(result_path)), "imu_data")
    p = os.path.join(folder, stem + ".csv")
    return p if os.path.exists(p) else None


def second_order_fit(responses):
    """What the step responses say about the loop, as a second-order system: the damping ratio from the overshoot, the damped and
    natural frequencies from the time to the peak, the settling time that implies, and the Kd / Kp ratio of a PD loop with those
    (2 zeta / omega_n). From the means over the steps. {} with nothing to go on."""
    ov = [r["overshoot_pct"] for r in responses if r.get("overshoot_pct") == r.get("overshoot_pct")]
    tp = [r["peak_s"] for r in responses if r.get("peak_s") and r["peak_s"] > 0]
    if not ov or not tp:
        return {}
    mp = sum(ov) / len(ov) / 100.0; tpm = sum(tp) / len(tp)
    out = {"overshoot_pct": 100 * mp, "peak_s": tpm}
    if mp > 0.001:
        ln = math.log(mp)
        zeta = -ln / math.sqrt(math.pi ** 2 + ln * ln)
        wd = math.pi / tpm
        wn = wd / math.sqrt(max(1e-9, 1.0 - zeta * zeta))
        out.update({"zeta": zeta, "wd": wd, "wn": wn, "settle_est_s": 4.0 / (zeta * wn) if zeta * wn > 0 else float("nan"), "kd_over_kp_s": 2 * zeta / wn, "damping": "under-damped"})
    else:
        out.update({"zeta": 1.0, "damping": "critically or over-damped (no overshoot)", "wn": 1.8 / tpm if tpm > 0 else float("nan")})
        out["kd_over_kp_s"] = 2.0 / out["wn"] if out["wn"] == out["wn"] and out["wn"] > 0 else float("nan")
    return out


def tuning_text(fit, responses):
    if not fit:
        return "No step responses in this run: the test has no step moves, or no IMU was recorded."
    lines = ["Second-order fit over %d step%s (means):" % (len(responses), "" if len(responses) == 1 else "s")]
    lines.append("  overshoot %.1f %%, time to the peak %.3f s" % (fit["overshoot_pct"], fit["peak_s"]))
    if fit.get("damping") == "under-damped":
        lines.append("  damping ratio zeta = %.3f (%s)" % (fit["zeta"], fit["damping"]))
        lines.append("  damped frequency %.2f rad/s (%.2f Hz), natural frequency %.2f rad/s" % (fit["wd"], fit["wd"] / (2 * math.pi), fit["wn"]))
        lines.append("  settling time the fit implies (2 %%): %.2f s" % fit["settle_est_s"])
        lines.append("  Kd / Kp of a PD loop with this response: %.4f s" % fit["kd_over_kp_s"])
        lines.append("")
        lines.append("Reading it: overshoot comes from zeta - 5 %% needs zeta 0.69, 10 %% zeta 0.59, 25 %% zeta 0.40;")
        lines.append("  raising Kd raises zeta (less overshoot, slower peak), raising Kp raises omega_n (faster, more overshoot).")
        for target, z in ((10.0, 0.591), (5.0, 0.690)):
            if fit["overshoot_pct"] > target:
                lines.append("  for %.0f %% overshoot at this Kp: Kd x %.2f (zeta %.2f -> %.2f)" % (target, z / fit["zeta"], fit["zeta"], z))
    else:
        lines.append("  %s; natural frequency about %.2f rad/s from the peak time" % (fit["damping"], fit["wn"]))
        lines.append("  Kd / Kp of a critically damped PD loop at that frequency: %.4f s" % fit["kd_over_kp_s"])
        lines.append("")
        lines.append("Reading it: no overshoot - the loop is as damped as it needs to be; lower Kd (or raise Kp) for a faster response until a little overshoot shows.")
    return "\n".join(lines)


class StepPlot(tk.Canvas):
    """The IMU channel over the run, the steps marked: each step's start as a line, its final value as a dashed level over the hold."""

    def __init__(self, parent, width=900, height=260):
        super().__init__(parent, width=width, height=height, bg=T.PLOT_BG, highlightthickness=1, highlightbackground=T.EDGE)

    def draw(self, t, y, responses, channel):
        self.delete("all")
        w, h = int(self.winfo_width() or int(self["width"])), int(self.winfo_height() or int(self["height"]))
        if w < 40 or h < 40:
            w, h = 900, 260
        pts = [(a, b) for a, b in zip(t, y) if b == b]
        if len(pts) < 2:
            self.create_text(w / 2, h / 2, text="no IMU log for this run (<run>_imu_monitor_<NNN>.csv beside the report)", fill=T.PLOT_TEXT); return
        t0, t1 = pts[0][0], pts[-1][0]; lo, hi = min(b for _, b in pts), max(b for _, b in pts)
        if hi - lo < 1e-9:
            hi, lo = hi + 0.5, lo - 0.5
        pad = 0.08 * (hi - lo); lo -= pad; hi += pad
        tx = lambda tt: 40 + (tt - t0) / max(t1 - t0, 1e-9) * (w - 50)
        ty = lambda v: h - 20 - (v - lo) / (hi - lo) * (h - 40)
        for k in range(6):
            v = lo + (hi - lo) * k / 5; self.create_line(40, ty(v), w - 10, ty(v), fill=T.PLOT_GRID)
            self.create_text(36, ty(v), anchor="e", text="%.3g" % v, fill=T.PLOT_TEXT, font=("TkDefaultFont", 7))
        for k in range(11):
            tt = t0 + (t1 - t0) * k / 10; self.create_line(tx(tt), 20, tx(tt), h - 20, fill=T.PLOT_GRID)
            self.create_text(tx(tt), h - 10, text="%.1fs" % tt, fill=T.PLOT_TEXT, font=("TkDefaultFont", 7))
        step = max(1, len(pts) // 4000)
        coords = []
        for a, b in pts[::step]:
            coords.extend((tx(a), ty(b)))
        self.create_line(*coords, fill=T.PALETTE[0], width=1)
        for r in responses:
            ts = r.get("t_s")
            if ts is None:
                continue
            self.create_line(tx(ts), 20, tx(ts), h - 20, fill=T.WARN, dash=(3, 3))
            self.create_text(tx(ts) + 2, 24, anchor="nw", text="step %s" % r.get("step", ""), fill=T.WARN, font=("TkDefaultFont", 7))
            if r.get("final_deg") == r.get("final_deg") and r.get("hold_s"):
                self.create_line(tx(ts), ty(r["final_deg"]), tx(ts + r["hold_s"]), ty(r["final_deg"]), fill=T.OK, dash=(2, 4))
        self.create_text(w - 12, 8, anchor="ne", text=channel, fill=T.PLOT_TEXT, font=("TkDefaultFont", 8, "bold"))


class RepeatPlot(tk.Canvas):
    """Left: the selected row's runs overlaid on one time base with the mean dashed (a track: each run's distance from the mean path);
    right: every row's RMS deviation as a share of its range, a bar each, the selected one marked - the picture of which signal
    repeats and which does not."""

    def __init__(self, parent, width=1100, height=300):
        super().__init__(parent, width=width, height=height, bg=T.PLOT_BG, highlightthickness=1, highlightbackground=T.EDGE)
        self.bind("<Configure>", lambda e: self.draw(*self._last) if getattr(self, "_last", None) else None)
        self._last = None

    def draw(self, item, items, title):
        self._last = (item, items, title)
        self.delete("all")
        w, h = int(self.winfo_width() or int(self["width"])), int(self.winfo_height() or int(self["height"]))
        if w < 80 or h < 60:
            w, h = 1100, 300
        if not items:
            self.create_text(w / 2, h / 2, text="press Analyze: the last runs of this test, compared", fill=T.PLOT_TEXT); return
        wl = int(w * 0.62)
        # left: the overlay
        if item:
            grid = item["grid"]; labels = list(item["curves"].keys())
            if item["kind"] == "track":
                series = {k: item["dev"][k] for k in labels}; mean = None; ylab = "distance from the mean path (mm)"
            else:
                series = {k: item["curves"][k][0] for k in labels}; mean = item["mean"][0]; ylab = item.get("unit", "")
                if item["kind"] == "compare":                                    # two IMUs of the newest run that has both: no mean, the difference in the title
                    mean = None; ylab = "%s   difference: RMS %.3g, max %.3g, mean %+.3g" % (ylab, item["rms"], item["max"], item.get("bias", float("nan")))
            vals = [v for k in labels for v in series[k] if v == v] + ([v for v in mean if v == v] if mean else [])
            if len(grid) >= 2 and vals:
                lo, hi = min(vals), max(vals)
                if hi - lo < 1e-9:
                    hi, lo = hi + 0.5, lo - 0.5
                pad = 0.08 * (hi - lo); lo -= pad; hi += pad
                t1 = grid[-1] or 1.0
                tx = lambda tt: 44 + tt / t1 * (wl - 60)
                ty = lambda v: h - 22 - (v - lo) / (hi - lo) * (h - 46)
                for k in range(6):
                    v = lo + (hi - lo) * k / 5; self.create_line(44, ty(v), wl - 16, ty(v), fill=T.PLOT_GRID)
                    self.create_text(40, ty(v), anchor="e", text="%.3g" % v, fill=T.PLOT_TEXT, font=("TkDefaultFont", 7))
                for k in range(6):
                    tt = t1 * k / 5; self.create_line(tx(tt), 24, tx(tt), h - 22, fill=T.PLOT_GRID)
                    self.create_text(tx(tt), h - 12, text="%.1fs" % tt, fill=T.PLOT_TEXT, font=("TkDefaultFont", 7))
                for i, k in enumerate(labels):
                    coords = []
                    for tt, v in zip(grid, series[k]):
                        if v == v:
                            coords.extend((tx(tt), ty(v)))
                    if len(coords) >= 4:
                        self.create_line(*coords, fill=T.PALETTE[i % len(T.PALETTE)], width=1)
                    self.create_text(48, 28 + 12 * i, anchor="nw", text=k, fill=T.PALETTE[i % len(T.PALETTE)], font=("TkDefaultFont", 7))
                if mean:
                    coords = []
                    for tt, v in zip(grid, mean):
                        if v == v:
                            coords.extend((tx(tt), ty(v)))
                    if len(coords) >= 4:
                        self.create_line(*coords, fill=T.PLOT_TEXT, width=1, dash=(4, 3))
                    self.create_text(48, 28 + 12 * len(labels), anchor="nw", text="mean (dashed)", fill=T.PLOT_TEXT, font=("TkDefaultFont", 7))
                self.create_text(wl - 16, 8, anchor="ne", text="%s   %s" % (title, ylab), fill=T.PLOT_TEXT, font=("TkDefaultFont", 8, "bold"))
        else:
            self.create_text(wl / 2, h / 2, text="select a row", fill=T.PLOT_TEXT)
        # right: the bars
        x0 = wl + 16; bw = w - x0 - 12
        shares = []
        for it in items:
            rng = it.get("range", 0.0) or 0.0
            shares.append((it, (100.0 * it["rms"] / rng) if rng > 1e-12 and it["rms"] == it["rms"] else 0.0))
        shares.sort(key=lambda p: -p[1])
        top = max([s for _, s in shares] + [1.0])
        self.create_text(x0, 8, anchor="nw", text="RMS deviation as % of each signal's range (largest first)", fill=T.PLOT_TEXT, font=("TkDefaultFont", 8, "bold"))
        rows = min(len(shares), max(1, (h - 40) // 14))
        for i, (it, sh) in enumerate(shares[:rows]):
            y = 26 + i * 14
            src_ = ("vs " + it["source"].split(" vs ", 1)[-1]) if it["kind"] == "compare" else it["source"]
            src_ = src_ if len(src_) <= 24 else src_[:13] + "\u2026" + src_[-10:]     # an IMU's name: its start and its serial number's end
            label = "%s %s" % (src_, it["signal"] if it["kind"] != "track" else "track")
            self.create_text(x0, y + 6, anchor="w", text=label[:40], fill=T.ACCENT if it is item else T.PLOT_TEXT, font=("TkDefaultFont", 7))
            bx = x0 + 215; bl = max(2, (bw - 265) * sh / top)
            self.create_rectangle(bx, y + 1, bx + bl, y + 11, fill=T.ACCENT if it is item else T.PALETTE[1], outline="")
            self.create_text(bx + bl + 4, y + 6, anchor="w", text="%.1f %%" % sh, fill=T.PLOT_TEXT, font=("TkDefaultFont", 7))
        if len(shares) > rows:
            self.create_text(x0, 26 + rows * 14 + 4, anchor="nw", text="... %d more" % (len(shares) - rows), fill=T.PLOT_TEXT, font=("TkDefaultFont", 7))


class AnalyzeWindow(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("AxonDrive Analyze")
        from .gui_monitor import MonitorWindow
        self.geometry(MonitorWindow._beside(app, width=1180, height=760))
        self.minsize(900, 560)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.results = []; self.current = None; self.responses = []
        self._build()
        self.refresh()

    def _build(self):
        top = ttk.Frame(self, padding=(8, 6)); top.pack(fill="x")
        ttk.Label(top, text="Result").pack(side="left")
        self.var_result = tk.StringVar()
        self.cmb = ttk.Combobox(top, textvariable=self.var_result, state="readonly", width=60); self.cmb.pack(side="left", padx=6)
        self.cmb.bind("<<ComboboxSelected>>", lambda e: self._pick())
        ttk.Button(top, text="Refresh", width=8, command=self.refresh).pack(side="left", padx=2)
        ttk.Button(top, text="Open ...", width=9, command=self._open).pack(side="left", padx=2)
        ttk.Button(top, text="Close", width=7, command=self.close).pack(side="right")
        self.lbl_head = ttk.Label(top, text="", foreground=MUTED); self.lbl_head.pack(side="left", padx=12)
        self.nb = ttk.Notebook(self); self.nb.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        page1 = ttk.Frame(self.nb); self.nb.add(page1, text="Step responses")
        body = tk.PanedWindow(page1, orient="vertical", sashwidth=8, sashrelief="raised", bd=0); body.pack(fill="both", expand=True)
        upper = ttk.Frame(body)
        ttk.Label(upper, text="Step responses measured by the IMU (imu_analysis.step_response: the attitude channel with the largest swing over each step move)", foreground=MUTED).pack(anchor="w")
        self.tree = ttk.Treeview(upper, columns=[c for c, _, _ in COLS], show="headings", height=12)
        for c, head, width in COLS:
            self.tree.heading(c, text=head); self.tree.column(c, width=width, anchor="e" if c not in ("step", "channel") else "w")
        self.tree.pack(fill="both", expand=True, pady=(2, 4))
        self.tree.tag_configure("summary", foreground=T.ACCENT)
        self.tree.tag_configure("fail", foreground=BAD)
        body.add(upper, minsize=180, stretch="always")
        lower = ttk.Frame(body)
        self.plot = StepPlot(lower); self.plot.pack(side="left", fill="both", expand=True)
        right = ttk.Frame(lower, width=380); right.pack(side="left", fill="y", padx=(8, 0)); right.pack_propagate(False)
        ttk.Label(right, text="Criteria", font=("TkDefaultFont", 9, "bold")).pack(anchor="w")
        self.txt_crit = tk.Text(right, height=5, width=48, wrap="word", font=("TkFixedFont", 9), bg=T.PANEL2, fg=T.TEXT, relief="flat"); self.txt_crit.pack(fill="x")
        ttk.Label(right, text="PD tuning read-out", font=("TkDefaultFont", 9, "bold")).pack(anchor="w", pady=(6, 0))
        self.txt_tune = tk.Text(right, height=14, width=48, wrap="word", font=("TkFixedFont", 9), bg=T.PANEL2, fg=T.TEXT, relief="flat"); self.txt_tune.pack(fill="both", expand=True)
        body.add(lower, minsize=240, stretch="always")
        self._build_repeat()

    # ---- repeatability (0.8.98)
    REPEAT_COLS = (("kind", "Kind", 65), ("source", "Source (IMU)", 420), ("signal", "Signal", 170), ("unit", "Unit", 50), ("runs", "Runs", 45),
                   ("rms", "RMS dev", 80), ("max", "Max dev", 80), ("max_at_s", "at (s)", 55), ("worst", "Worst run", 170),
                   ("spread_max", "Spread of max", 95), ("spread_min", "Spread of min", 95), ("range", "Range", 80), ("bias", "Mean diff", 80))

    def _build_repeat(self):
        """The Repeatability tab: the last n runs of the test shown, compared track by track and signal by signal (repeatability.py);
        the table, the overlay of the selected row's runs and a bar chart of every row's deviation as a share of its range."""
        page = ttk.Frame(self.nb); self.nb.add(page, text="Repeatability")
        top = ttk.Frame(page, padding=(0, 6)); top.pack(fill="x")
        ttk.Label(top, text="Compare the last").pack(side="left")
        self.var_n = tk.StringVar(value=str(RP.DEFAULT_RUNS))
        ttk.Spinbox(top, from_=2, to=50, width=4, textvariable=self.var_n).pack(side="left", padx=4)
        ttk.Label(top, text="runs of this test (the one shown and those before it); signals aligned at").pack(side="left")
        self.var_align = tk.StringVar(value=RP.ALIGN_FIRST_MOVE)
        ttk.Combobox(top, textvariable=self.var_align, values=(RP.ALIGN_FIRST_MOVE, RP.ALIGN_TEST_START), state="readonly", width=11).pack(side="left", padx=4)
        ttk.Button(top, text="Analyze", width=10, command=self._repeat_analyze).pack(side="left", padx=(12, 2))
        ttk.Button(top, text="Save table", width=10, command=self._repeat_save).pack(side="left", padx=2)
        self.lbl_repeat = ttk.Label(top, text="", foreground=MUTED); self.lbl_repeat.pack(side="left", padx=12)
        ttk.Label(page, text="For every track and monitor signal: the runs on one time base (a track since its first point; a signal since the run's first move, or the test's start), the mean curve as the "
                  "reference, each run's deviation from it - RMS and maximum - in the signal's unit (a track: the 3-D distance, mm); spread: the standard deviation over the runs of each run's maximum / minimum (a track: of its path length). "
                  "Every IMU of a run is named in Source and compared with the same IMU of the other runs. The compare rows put two IMUs of a run side by side: RMS and maximum of their DIFFERENCE over the runs, and its mean (the offset between them) - "
                  "on the link's attitude in the robot frame and the size of the angular rate, which two IMUs on one link must agree on, and on the g force, which differs where they sit apart.", foreground=MUTED, wraplength=1100, justify="left").pack(anchor="w")
        body = tk.PanedWindow(page, orient="vertical", sashwidth=8, sashrelief="raised", bd=0); body.pack(fill="both", expand=True)
        upper = ttk.Frame(body)
        self.tree_rep = ttk.Treeview(upper, columns=[c for c, _, _ in self.REPEAT_COLS], show="headings", height=12)
        for c, head, width in self.REPEAT_COLS:
            self.tree_rep.heading(c, text=head); self.tree_rep.column(c, width=width, anchor="w" if c in ("kind", "source", "signal", "unit", "worst") else "e")
        sb = ttk.Scrollbar(upper, orient="vertical", command=self.tree_rep.yview); self.tree_rep.configure(yscrollcommand=sb.set)
        hb = ttk.Scrollbar(upper, orient="horizontal", command=self.tree_rep.xview); self.tree_rep.configure(xscrollcommand=hb.set)   # the IMU names make the table wide (0.8.104)
        hb.pack(side="bottom", fill="x")
        self.tree_rep.pack(side="left", fill="both", expand=True, pady=(2, 4)); sb.pack(side="left", fill="y", pady=(2, 4))
        self.tree_rep.tag_configure("track", foreground=T.ACCENT)
        self.tree_rep.tag_configure("compare", foreground=T.WARN)
        self.tree_rep.bind("<<TreeviewSelect>>", lambda e: self._repeat_plot_selected())
        body.add(upper, minsize=160, stretch="always")
        self.plot_rep = RepeatPlot(body); body.add(self.plot_rep, minsize=220, stretch="always")
        self.repeat = None; self._repeat_items = []

    def _repeat_runs(self):
        try:
            n = max(2, int(self.var_n.get()))
        except ValueError:
            n = RP.DEFAULT_RUNS
        if not self.current:
            return [], n
        try:
            with open(self.current) as fh:
                test_id = str(json.load(fh).get("test_id", ""))
        except Exception:
            return [], n
        return RP.find_runs(results_dir(), test_id, up_to=self.current, n=n), n

    def _repeat_analyze(self, sync=False):
        """Read the last n runs' files in a thread (a run's monitor files are tens of thousands of rows) and fill the table; sync
        runs it here (the tests)."""
        runs, n = self._repeat_runs()
        for i in self.tree_rep.get_children():
            self.tree_rep.delete(i)
        self.repeat = None; self._repeat_items = []; self.plot_rep.draw(None, [], "")
        if len(runs) < 2:
            self.lbl_repeat.configure(text="only %d run of this test in test_results/ - two or more are needed" % len(runs) if runs else "no run folder for this result (0.8.97 runs only)", foreground=BAD)
            return
        self.lbl_repeat.configure(text="reading %d runs ..." % len(runs), foreground=MUTED)
        def work():
            try:
                res = RP.analyze(runs, progress=lambda txt: self.after(0, lambda: self.lbl_repeat.configure(text=txt, foreground=MUTED)) if not sync else None, align=self.var_align.get())
            except Exception as e:
                self.after(0, lambda: self.lbl_repeat.configure(text="analysis failed: %s" % e, foreground=BAD)); return
            if sync:
                self._repeat_show(res)
            else:
                self.after(0, lambda: self._repeat_show(res))
        if sync:
            work()
        else:
            import threading
            threading.Thread(target=work, name="repeatability", daemon=True).start()

    def _repeat_show(self, res):
        self.repeat = res; self._repeat_items = res["items"]
        rows = RP.table_rows(res)
        for i, (it, r) in enumerate(zip(res["items"], rows)):
            fmt = lambda v: ("%.4g" % v) if isinstance(v, (int, float)) and v == v else "-"
            vals = [r["kind"], r["source"], r["signal"], r["unit"], r["runs"], fmt(r["rms"]), fmt(r["max"]), fmt(r["max_at_s"]), r["worst"], fmt(r["spread_max"]), fmt(r["spread_min"]), fmt(r["range"]), fmt(r["bias"])]
            self.tree_rep.insert("", "end", iid="r%d" % i, values=vals, tags=(r["kind"],))
        runs = res["runs"]
        imus = []
        for r_ in runs:
            for e in r_.imus:
                if e.get("short") and e["short"] not in imus:
                    imus.append(e["short"])
        self.lbl_repeat.configure(text="%d runs (%s ... %s): %d tracks, %d signals, %d IMU comparisons; IMUs: %s" % (
            len(runs), runs[0].label, runs[-1].label, sum(1 for i in res["items"] if i["kind"] == "track"), sum(1 for i in res["items"] if i["kind"] == "monitor"),
            sum(1 for i in res["items"] if i["kind"] == "compare"), "; ".join(imus) if imus else "not named in these runs (before 0.8.104)"), foreground=OK if res["items"] else BAD)
        first = self.tree_rep.get_children()[:1]
        if first and first[0] is not None:
            self.tree_rep.selection_set(first[0])
        self._repeat_plot_selected()

    def _repeat_plot_selected(self):
        sel = self.tree_rep.selection()
        try:
            idx = int(str(sel[0])[1:]) if sel else -1
        except ValueError:
            idx = -1
        item = self._repeat_items[idx] if 0 <= idx < len(self._repeat_items) else None
        self.plot_rep.draw(item, self._repeat_items, "%s %s %s" % (item["source"], item["signal"], item["unit"]) if item else "")

    def _repeat_save(self):
        """The table as <run>_repeatability_<NNN>.csv in the run's folder."""
        if not self.repeat or not self.current:
            self.lbl_repeat.configure(text="nothing to save: press Analyze first", foreground=BAD); return
        base = os.path.basename(self.current)
        path = os.path.join(os.path.dirname(self.current), base.replace("_report_", "_repeatability_").rsplit(".", 1)[0] + ".csv") if "_report_" in base else os.path.join(os.path.dirname(self.current), "repeatability.csv")
        try:
            n = RP.write_csv(path, self.repeat)
        except Exception as e:
            self.lbl_repeat.configure(text="not saved: %s" % e, foreground=BAD); return
        self.lbl_repeat.configure(text="saved %d rows to %s" % (n, path), foreground=OK)
        self.app.log("repeatability: %d rows -> %s" % (n, path))

    # ---- the results
    def refresh(self):
        self.results = list_results()
        self.cmb.configure(values=[lab for _, lab in self.results])
        if self.results:
            if self.current not in [p for p, _ in self.results]:
                self.cmb.current(0); self._pick()
        else:
            self.lbl_head.configure(text="no results yet (results/)"); self._show(None)

    def _pick(self):
        try:
            i = self.cmb.current()
        except Exception:
            i = -1
        if 0 <= i < len(self.results):
            self.load(self.results[i][0])

    def _open(self):
        p = filedialog.askopenfilename(initialdir=results_dir(), filetypes=[("Result files", "*.json")])
        if p:
            self.load(p)

    def load(self, path):
        """A result file: its step responses, criteria, tuning read-out and the IMU log's plot."""
        try:
            with open(path) as fh:
                r = json.load(fh)
        except Exception as e:
            self.lbl_head.configure(text="cannot read %s: %s" % (path, e), foreground=BAD); return
        self.current = path
        self._show(r, path)

    def _show(self, r, path=None):
        for i in self.tree.get_children():
            self.tree.delete(i)
        self.txt_crit.delete("1.0", "end"); self.txt_tune.delete("1.0", "end")
        if not r:
            self.plot.draw([], [], [], ""); return
        imus_ = [e for e in (r.get("imus") or []) if isinstance(e, dict)]          # 0.8.104: which IMU the step responses and criteria are of
        imu_txt = ("   IMU: %s%s" % (next((e.get("short", "") for e in imus_ if e.get("primary")), imus_[0].get("short", "")),
                                    (" (+ %s)" % ", ".join(e.get("short", "") for e in imus_ if not e.get("primary"))) if len(imus_) > 1 else "")) if imus_ else ""
        self.lbl_head.configure(text="%s  %s  -  %s  (%s)%s" % (r.get("test_id", ""), r.get("name", ""), r.get("outcome", ""), r.get("started", ""), imu_txt), foreground=OK if r.get("outcome") == "PASS" else (BAD if r.get("outcome") else MUTED))
        metrics = r.get("metrics") or {}
        responses = [x for x in (metrics.get("step.responses") or []) if isinstance(x, dict)]
        self.responses = responses
        for x in responses:
            vals = [str(x.get("step", "")), x.get("channel", "")] + [("%.3f" % x[k]) if isinstance(x.get(k), (int, float)) and x[k] == x[k] else "-" for k, _, _ in COLS[2:]]
            self.tree.insert("", "end", values=vals)
        if responses:
            for st in ("max", "min", "mean"):
                row = [st, ""]
                for k, _, _ in COLS[2:]:
                    v = metrics.get("step.%s.%s" % (k, st))
                    row.append(("%.3f" % v) if isinstance(v, (int, float)) else "-")
                self.tree.insert("", "end", values=row, tags=("summary",))
        else:
            self.tree.insert("", "end", values=("-", "no step moves analyzed", "", "", "", "", "", "", "", ""))
        crit = r.get("criteria") or []
        self.txt_crit.insert("end", "\n".join(("PASS  " if c.get("ok") else "FAIL  ") + str(c.get("text", "")) for c in crit) if crit else "no criteria in this test")
        self.txt_tune.insert("end", tuning_text(second_order_fit(responses), responses))
        # the IMU log beside the result: the channel of the first response over the run, the steps marked
        log = imu_log_for(path) if path else None
        ch = responses[0]["channel"] if responses else "att_pitch"
        if log:
            try:
                t, cols = AN.read_csv(log, every=2)
                self.plot.draw(t, cols.get(ch, []), responses, "%s  (%s)" % (ch, os.path.basename(log)))
                return
            except Exception as e:
                self.app.log("analyze: %s: %s" % (log, e))
        self.plot.draw([], [], responses, ch)

    def close(self):
        try:
            self.app.analyze_window = None
        except Exception:
            pass
        self.destroy()
