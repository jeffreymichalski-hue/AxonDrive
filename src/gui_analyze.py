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
        body = tk.PanedWindow(self, orient="vertical", sashwidth=8, sashrelief="raised", bd=0); body.pack(fill="both", expand=True, padx=8, pady=(0, 8))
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
        self.lbl_head.configure(text="%s  %s  -  %s  (%s)" % (r.get("test_id", ""), r.get("name", ""), r.get("outcome", ""), r.get("started", "")), foreground=OK if r.get("outcome") == "PASS" else (BAD if r.get("outcome") else MUTED))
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
