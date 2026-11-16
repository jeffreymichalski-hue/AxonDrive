"""Sensors page: the IMUs on the selected boards, live and calibrated the way QGroundControl calibrates a vehicle's sensors.

Everything that blocks (the firmware's read/write/verify commands, the captures) runs on a worker thread and reports back through
app.ui_call; the page itself opens no window: the calibration wizard is a panel inside the page."""
import math
import threading
import time
import tkinter as tk
from tkinter import ttk

from . import sensors as S
from . import theme as T

OK, WARN, BAD, MUTED = "#2b8a3e", "#c87a1a", "#c92a2a", "#6c757d"
SIDE_COLORS = ("#51cf66", "#ff6b6b", "#4dabf7", "#ffd43b", "#cc5de8", "#ff922b")


def _quat_to_matrix(q):
    x, y, z, w = q
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0; x, y, z, w = x / n, y / n, z / n, w / n
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]


class ImuView(tk.Canvas):
    """The IMU as the simulator window draws it under the motors: a horizon with the attitude, gravity and rate as bars, the quaternion."""

    def __init__(self, parent, height=170):
        super().__init__(parent, height=height, bg="#14181c", highlightthickness=0)

    def draw(self, r, title=None):
        self.delete("all"); w = int(self.winfo_width() or 520); h = int(self.winfo_height() or 170)
        if w < 80:
            w = 520
        rpy = r.get("rpy", (0, 0, 0)); roll, pitch = rpy[0], rpy[1]
        # left: a horizon
        hw, hh = int(h * 1.3), h - 8; hx, hy = 8, 4; cx, cy = hx + hw / 2, hy + hh / 2
        ph = cy + pitch * (hh / 90.0)
        a = math.radians(roll); dx, dy = math.cos(a) * hw, math.sin(a) * hw
        self.create_polygon(cx - dx, ph - dy, cx + dx, ph + dy, cx + dx, ph + dy + 3 * hh, cx - dx, ph - dy + 3 * hh, fill="#6b4f2a", outline="")
        self.create_polygon(cx - dx, ph - dy, cx + dx, ph + dy, cx + dx, ph + dy - 3 * hh, cx - dx, ph - dy - 3 * hh, fill="#2f6fb0", outline="")
        self.create_rectangle(0, 0, hx, h, fill="#14181c", outline=""); self.create_rectangle(hx + hw, 0, w, h, fill="#14181c", outline="")
        self.create_rectangle(0, 0, w, hy, fill="#14181c", outline=""); self.create_rectangle(0, hy + hh, w, h, fill="#14181c", outline="")
        self.create_line(cx - 30, cy, cx - 8, cy, fill="#ffd43b", width=3); self.create_line(cx + 8, cy, cx + 30, cy, fill="#ffd43b", width=3)
        self.create_oval(cx - 3, cy - 3, cx + 3, cy + 3, fill="#ffd43b", outline="")
        if title:
            self.create_text(hx + 6, hy + 4, anchor="nw", text="%s - IMU" % title, fill="#e9ecef", font=("TkDefaultFont", 9, "bold"))
        self.create_text(hx + 6, hy + hh - 4, anchor="sw", text="roll %+.1f  pitch %+.1f  yaw %+.1f" % tuple(rpy), fill="#e9ecef", font=("TkFixedFont", 9))
        # right: acceleration and rate as bars, the health line
        x0 = hx + hw + 14; bw = w - x0 - 12
        if bw > 60:
            acc = r.get("accel", [0, 0, 0]); gy = r.get("gyro", [0, 0, 0])
            for k, (lab, vals, full, unit, cols) in enumerate((("accel", acc, 12.0, "m/s\u00b2", ("#ff6b6b", "#51cf66", "#4dabf7")), ("gyro", gy, 0.05, "rad/s", ("#ff8787", "#69db7c", "#74c0fc")))):
                top = hy + 6 + k * (hh / 2)
                self.create_text(x0, top, anchor="nw", text="%s (%s)" % (lab, unit), fill="#adb5bd", font=("TkFixedFont", 8))
                for i, v in enumerate(vals):
                    yy = top + 16 + i * 14; mid = x0 + 14 + (bw - 14) / 2
                    self.create_text(x0, yy, anchor="w", text="XYZ"[i], fill=cols[i], font=("TkDefaultFont", 8, "bold"))
                    self.create_line(x0 + 14, yy, x0 + bw, yy, fill="#2b3640"); self.create_line(mid, yy - 5, mid, yy + 5, fill="#3a4a5a")
                    f = max(-1.0, min(1.0, v / full)); self.create_rectangle(mid, yy - 4, mid + f * (bw - 14) / 2, yy + 4, fill=cols[i], outline="")
                    self.create_text(x0 + bw, yy - 9, anchor="e", text="%+.3f" % v, fill="#e9ecef", font=("TkFixedFont", 8))
            q = r.get("quat")
            st = "streaming" if r.get("ok") else "no data"
            if r.get("faults"):
                st += "  " + ", ".join(r["faults"])
            self.create_text(x0, hy + hh - 4, anchor="sw", text=st + (("   q %+.3f %+.3f %+.3f %+.3f" % tuple(q)) if q else ""), fill="#51cf66" if r.get("ok") else "#ff6b6b", font=("TkFixedFont", 8))


class SensorsPage(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.imus = []
        self.cur = None
        self._busy = False
        self._wizard = None
        self._build()
        self._tick()

    # ------------------------------------------------------------------ layout
    def _build(self):
        ttk.Label(self, text="The IMUs the selected boards publish. Status, live attitude, and the calibrations the firmware stores in the IMU: "
                             "mount orientation, six-side orientation fit, gyro bias, level horizon.", wraplength=980, justify="left").pack(anchor="w", pady=(0, 6))
        top = ttk.Frame(self); top.pack(fill="x")
        cols = ("host", "kind", "status", "config", "packets", "serial", "firmware")
        self.tree = ttk.Treeview(top, columns=cols, show="headings", height=4)
        for c, w in zip(cols, (140, 200, 220, 70, 150, 100, 90)):
            self.tree.heading(c, text=c.upper()); self.tree.column(c, width=w, anchor="w")
        self.tree.pack(side="left", fill="x", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._pick())
        bt = ttk.Frame(top); bt.pack(side="left", padx=8)
        ttk.Button(bt, text="Rescan", command=self.refresh).pack(fill="x")
        ttk.Button(bt, text="Read from IMU", command=lambda: self._run(self._do_read, "reading the IMU's stored calibration")).pack(fill="x", pady=2)
        ttk.Button(bt, text="Verify", command=lambda: self._run(self._do_verify, "verifying the IMU against the board")).pack(fill="x")
        self.lbl_none = ttk.Label(self, text="", foreground=MUTED); self.lbl_none.pack(anchor="w")
        # a VN-100 on a serial port (its USB adapter): the sensor's own protocol, no board in between
        ser = ttk.Frame(self); ser.pack(fill="x", pady=(4, 0))
        ttk.Label(ser, text="USB / serial IMU:").pack(side="left")
        self.v_port = tk.StringVar(value=""); self.v_baud = tk.StringVar(value="auto")
        self.cmb_port = ttk.Combobox(ser, textvariable=self.v_port, width=22, postcommand=self._list_ports); self.cmb_port.pack(side="left", padx=4)
        ttk.Label(ser, text="baud").pack(side="left")
        ttk.Entry(ser, textvariable=self.v_baud, width=8).pack(side="left", padx=(2, 6))
        ttk.Label(ser, text="rate").pack(side="left")
        self.v_rate = tk.StringVar(value="40")
        ttk.Combobox(ser, textvariable=self.v_rate, values=("20", "40", "50", "100", "200"), width=5, state="readonly").pack(side="left", padx=(2, 6))
        self.btn_ser = ttk.Button(ser, text="Connect", command=self._serial_connect); self.btn_ser.pack(side="left")
        ttk.Button(ser, text="Auto connect", command=self._serial_auto).pack(side="left", padx=4)
        self.btn_ser_off = ttk.Button(ser, text="Disconnect", command=self._serial_disconnect); self.btn_ser_off.pack(side="left")
        ttk.Button(ser, text="Set rate", command=lambda: self._run(self._do_stream, "setting the stream rate")).pack(side="left", padx=(8, 0))
        self.serial_imus = []
        self._auto_tried = False

        body = ttk.Frame(self); body.pack(fill="both", expand=True, pady=(8, 0))
        # left: QGC-style status badges and the calibration buttons
        left = ttk.LabelFrame(body, text="Calibration", padding=8); left.pack(side="left", fill="y", padx=(0, 8))
        self.badges = {}
        for key, text in (("orientation", "Orientation"), ("gyro", "Gyroscope"), ("level", "Level horizon")):
            row = tk.Frame(left, bg=T.BG); row.pack(fill="x", pady=2)
            b = tk.Label(row, text="  ", bg=MUTED, width=2); b.pack(side="left", padx=(0, 6))
            tk.Label(row, text=text, bg=T.BG, fg=T.TEXT, width=14, anchor="w").pack(side="left")
            self.badges[key] = b
        ttk.Separator(left).pack(fill="x", pady=6)
        ttk.Label(left, text="Mount orientation").pack(anchor="w")
        self.v_mount = tk.StringVar(value="ROTATION_NONE")
        ttk.Combobox(left, textvariable=self.v_mount, values=list(S.MOUNT_ORIENTATIONS), state="readonly", width=26).pack(anchor="w")
        ttk.Button(left, text="Apply mount orientation", command=lambda: self._run(self._do_mount, "writing the mount orientation")).pack(fill="x", pady=(2, 8))
        ttk.Button(left, text="Calibrate orientation (6 sides)", command=self._start_six_sides).pack(fill="x", pady=1)
        ttk.Button(left, text="Calibrate gyroscope (hold still)", command=self._start_gyro).pack(fill="x", pady=1)
        ttk.Button(left, text="Level horizon", command=lambda: self._run(self._do_level, "trimming the horizon")).pack(fill="x", pady=1)
        self.lbl_busy = ttk.Label(left, text="", foreground=WARN, wraplength=220); self.lbl_busy.pack(anchor="w", pady=(6, 0))

        # middle: live values and a horizon
        mid = ttk.LabelFrame(body, text="Live", padding=8); mid.pack(side="left", fill="both", expand=True)
        grid = ttk.Frame(mid); grid.pack(anchor="w")
        self.v = {}
        for r, (key, label) in enumerate((("accel", "Acceleration (m/s²)"), ("gyro", "Gyro (rad/s)"), ("quat", "Quaternion x y z w"), ("rpy", "Roll / pitch / yaw (deg)"),
                                          ("health", "Health"), ("faults", "Faults"))):
            ttk.Label(grid, text=label, foreground=MUTED).grid(row=r, column=0, sticky="w", padx=(0, 10))
            self.v[key] = ttk.Label(grid, text="-", font=("TkFixedFont", 10)); self.v[key].grid(row=r, column=1, sticky="w")
        self.horizon = tk.Canvas(mid, width=220, height=140, bg="#14181c", highlightthickness=0); self.horizon.pack(anchor="w", pady=(8, 0))
        # right: the wizard panel (six sides / gyro) and the matrices
        self.right = ttk.LabelFrame(body, text="Calibration data", padding=8); self.right.pack(side="left", fill="both", expand=True, padx=(8, 0))
        self.view = tk.Canvas(self.right, width=420, height=300, bg="#14181c", highlightthickness=0); self.view.pack(fill="x")
        self.wiz = ttk.Frame(self.right); self.wiz.pack(fill="x", pady=(6, 0))                          # the wizard's buttons, right under the drawing
        self.txt = tk.Text(self.right, height=9, width=48, font=("TkFixedFont", 9), bg=T.FIELD, fg=T.TEXT, relief="flat"); self.txt.pack(fill="both", expand=True, pady=(6, 0))
        self._view_mode = "attitude"                 # attitude | sphere | gyro | level
        self._view_data = {}
        self._spin = 0.0
        # simulator only: place and tilt the simulated body (the IMU in the simulator is mounted yawed 90 deg with a 1.5 deg roll error, and
        # its gyro has a bias, so the calibrations have something to find)
        self.simrow = ttk.Frame(mid)
        pl = ttk.Frame(self.simrow); pl.pack(anchor="w")
        ttk.Label(pl, text="Simulated body:").pack(side="left")
        for name, pose in (("Level", (0, 0, 0)), ("Upside down", (180, 0, 0)), ("Nose up", (0, 90, 0)), ("Nose down", (0, -90, 0)), ("Left side", (-90, 0, 0)), ("Right side", (90, 0, 0))):
            ttk.Button(pl, text=name, width=11, command=lambda p=pose: self._sim_place(p)).pack(side="left", padx=2)
        tl = ttk.Frame(self.simrow); tl.pack(anchor="w", pady=(2, 0))
        ttk.Label(tl, text="tilt  roll").pack(side="left")
        self.v_sim_roll = tk.DoubleVar(value=0.0); self.v_sim_pitch = tk.DoubleVar(value=0.0)
        ttk.Scale(tl, from_=-90, to=90, variable=self.v_sim_roll, command=lambda e: self._sim_tilt()).pack(side="left", padx=4)
        ttk.Label(tl, text="pitch").pack(side="left")
        ttk.Scale(tl, from_=-90, to=90, variable=self.v_sim_pitch, command=lambda e: self._sim_tilt()).pack(side="left", padx=4)

    # ------------------------------------------------------------------ discovery and selection
    def _list_ports(self):
        from . import vn100_serial as V
        self.cmb_port["values"] = V.list_ports()

    def _serial_auto(self):
        """Scan the USB serial ports for a VN-100 and connect to the first that answers (a worker; the page keeps painting)."""
        from . import vn100_serial as V
        if self._busy or self.serial_imus:
            return
        self._busy = "looking for a VN-100 on the USB ports"; self.lbl_busy.configure(text=self._busy + " ...")
        def work():
            port, baud, note = V.find_sensor(log=lambda m: self.app.log("sensors: " + m))
            def done():
                self._busy = False; self.lbl_busy.configure(text="")
                if port is None:
                    self.app.log("sensors: no VN-100 found (%s)" % note); return
                self.v_port.set(port); self.v_baud.set(str(baud))
                self.app.log("sensors: VN-100 (%s) answers on %s at %d" % (note, port, baud))
                self._serial_connect()
            self.app.ui_call(done)
        threading.Thread(target=work, daemon=True).start()

    def _serial_connect(self):
        from . import vn100_serial as V
        port = self.v_port.get().strip()
        if not port:
            self._serial_auto(); return
        try:
            baud = int(self.v_baud.get() or "auto")
        except ValueError:
            baud = "auto"
        if self._busy:
            return
        self._busy = "opening %s" % port; self.lbl_busy.configure(text=self._busy + " ...")
        def work():
            try:
                b = baud
                if b == "auto":
                    b, note = V.find_baud(port, log=lambda m: self.app.log("sensors: " + m))
                    if b is None:
                        raise RuntimeError("no baud rate answered (%s)" % note)
                    self.app.ui_call(self.v_baud.set, str(b))
                imu = V.SerialVN100(port, b, log=self.app.log, identify=False)
                time.sleep(0.4)
                try:
                    hz = int(self.v_rate.get())
                except ValueError:
                    hz = 40
                self.app.log("sensors: VN-100 session setup: " + ", ".join(imu.session_setup(hz)))
                time.sleep(0.6)
                r = imu.read()
                def done():
                    self._busy = False; self.lbl_busy.configure(text="")
                    self.serial_imus.append(imu); self.refresh()
                    self.app.log("sensors: VN-100 on %s: model %s, serial %s, firmware %s, %s" % (port, imu.model, imu.serial, imu.firmware,
                                 "streaming" if r["ok"] else "no VNYMR stream yet (press Start stream)"))
                self.app.ui_call(done)
            except Exception as e:
                self.app.ui_call(self._done, None, "open %s: %s" % (port, e))
        threading.Thread(target=work, daemon=True).start()

    def _serial_disconnect(self):
        for imu in self.serial_imus:
            try:
                imu.close()
            except Exception:
                pass
        self.serial_imus = []; self.refresh()

    def _do_stream(self, imu):
        if getattr(imu, "kind", "") != "vn100_serial":
            return "Set rate applies to a serial VN-100."
        try:
            hz = int(self.v_rate.get())
        except ValueError:
            hz = 40
        imu.set_async(hz); time.sleep(1.5); r = imu.read()
        return "VNYMR at %d Hz requested; measured %.0f lines/s: %s" % (hz, r.get("rate_hz", 0.0), "streaming" if r["ok"] else "no data; check the port and the baud rate")

    def refresh(self):
        if not self._auto_tried and not getattr(self, "serial_imus", []) and not self._busy:
            self._auto_tried = True
            from . import vn100_serial as V
            if V.list_ports():                                   # a USB serial port is there: see whether a VN-100 answers on it
                self.after(300, self._serial_auto)
        self.imus = S.find_imus(getattr(self.app, "motors", []) or []) + list(getattr(self, "serial_imus", []))
        for i in self.tree.get_children():
            self.tree.delete(i)
        for k, imu in enumerate(self.imus):
            self.tree.insert("", "end", iid=str(k), values=(imu.host, S.KINDS[imu.kind]["label"], "-", "-", "-", "-", "-"))
        if self.imus:
            self.lbl_none.configure(text="")
            self.tree.selection_set("0"); self._pick()
            self._run(self._do_identify, "reading serial number and firmware version", quiet=True)
        else:
            self.lbl_none.configure(text="No IMU yet. A board that publishes imu__ fields appears here once its motors are selected (Robots page); a VN-100 on USB connects with the row below.")
            self.cur = None
        sim = any(getattr(getattr(getattr(imu, "m", None), "b", None), "imu", False) for imu in self.imus)
        (self.simrow.pack(anchor="w", pady=(8, 0)) if sim else self.simrow.pack_forget())

    def _pick(self):
        sel = self.tree.selection()
        self.cur = self.imus[int(sel[0])] if sel and self.imus else None

    def _sim_tilt(self):
        self._sim_place((float(self.v_sim_roll.get()), float(self.v_sim_pitch.get()), 0.0))

    def _sim_place(self, pose):
        for imu in self.imus:
            b = getattr(getattr(imu, "m", None), "b", None)
            if getattr(b, "imu", False):
                b.imu_pose = list(pose)

    # ------------------------------------------------------------------ the live tick
    def _tick(self):
        try:
            key = tuple(id(mo["master"]) for mo in (getattr(self.app, "motors", []) or [])) + tuple(id(x) for x in getattr(self, "serial_imus", []))
            if key != getattr(self, "_motors_key", None):                  # the selection changed (a select or a disconnect): rescan by itself
                self._motors_key = key
                if self.winfo_ismapped() or self.imus:
                    self.refresh()
            if self.winfo_ismapped() and self.imus:
                for k, imu in enumerate(self.imus):
                    r = imu.read()
                    st = "OK" if r["ok"] else ("NO DATA" if r.get("no_data") or not r["ok"] else "?")
                    if r.get("faults"):
                        st += ": " + ", ".join(f.replace("IMU_REF_FRAME_", "ref frame ").lower() for f in r["faults"])
                    if r.get("dropped"):
                        st += " (packets dropped)"
                    p = r.get("packets", (0, 0, 0))
                    vals = list(self.tree.item(str(k), "values"))
                    vals[2], vals[3], vals[4] = st, r.get("config", "-"), ("%d sent, %d dropped, %d rx err" % p if imu.kind == "vn100" else "%.0f lines/s, %d lines, %d bad" % (r.get("rate_hz", 0.0), p[0], p[1]) if imu.kind == "vn100_serial" else "-")
                    self.tree.item(str(k), values=vals)
                if self.cur is not None:
                    self._show(self.cur.last or self.cur.read())
        except Exception:
            pass
        finally:
            self.after(200, self._tick)

    def _show(self, r):
        f3 = lambda v: " ".join("%+8.3f" % x for x in v)
        self.v["accel"].configure(text=f3(r.get("accel", [0, 0, 0])))
        self.v["gyro"].configure(text=f3(r.get("gyro", [0, 0, 0])))
        self.v["quat"].configure(text=" ".join("%+6.3f" % x for x in r["quat"]) if r.get("quat") else "-")
        rpy = r.get("rpy", (0, 0, 0)); self.v["rpy"].configure(text="%+7.1f %+7.1f %+7.1f" % tuple(rpy))
        self.v["health"].configure(text="streaming" if r.get("ok") else "no data", foreground=OK if r.get("ok") else BAD)
        self.v["faults"].configure(text=", ".join(r.get("faults", [])) or "none", foreground=BAD if r.get("faults") else OK)
        faults = set(r.get("faults", []))
        self.badges["orientation"].configure(bg=BAD if faults & {"IMU_REF_FRAME_MISSING", "IMU_REF_FRAME_INVALID", "IMU_REF_FRAME_UNKNOWN"} else
                                             WARN if "IMU_REF_FRAME_MISMATCH" in faults else OK if r.get("ok") else MUTED)
        self.badges["gyro"].configure(bg=OK if r.get("ok") else MUTED)
        self.badges["level"].configure(bg=OK if r.get("ok") and abs(rpy[0]) < 1.0 and abs(rpy[1]) < 1.0 else WARN if r.get("ok") else MUTED)
        self._draw_horizon(rpy[0], rpy[1])
        self._draw_view(r)

    # ------------------------------------------------------------------ the right pane's drawings
    def _project(self, v, az, el=22.0):
        """Orthographic projection of a body-frame vector after a view rotation (azimuth about z, then a tilt), to canvas units."""
        ca, sa = math.cos(math.radians(az)), math.sin(math.radians(az)); ce, se = math.cos(math.radians(el)), math.sin(math.radians(el))
        x = ca * v[0] - sa * v[1]; y = sa * v[0] + ca * v[1]; z = v[2]
        y2 = ce * y + se * z; z2 = -se * y + ce * z                     # tilt: look slightly from above
        return x, -z2, y2                                               # screen x, screen y (z up), depth

    def _draw_view(self, r):
        c = self.view; c.delete("all"); w = int(c.winfo_width() or 420); h = int(c.winfo_height() or 300)
        if w < 50 or h < 50:
            w, h = 420, 300
        cx, cy = w / 2, h / 2
        mode = self._view_mode
        if mode == "level":
            self._draw_level(r, cx, cy, min(w, h) * 0.40); return
        if mode == "gyro":
            self._draw_gyro(w, h); return
        self._spin = (self._spin + 0.6) % 360
        az = self._spin if mode == "sphere" else 30.0
        rad = min(w, h) * 0.36
        if mode == "sphere":
            c.create_text(8, 6, anchor="nw", text="captured gravity directions on the body sphere", fill="#adb5bd", font=("TkFixedFont", 9))
            for k in range(-60, 61, 30):                                 # latitude rings
                pts = []
                for a in range(0, 361, 10):
                    v = (math.cos(math.radians(k)) * math.cos(math.radians(a)), math.cos(math.radians(k)) * math.sin(math.radians(a)), math.sin(math.radians(k)))
                    x, y, d = self._project(v, az); pts.append((cx + x * rad, cy + y * rad, d))
                for i in range(len(pts) - 1):
                    col = "#3a4a5a" if pts[i][2] + pts[i + 1][2] >= 0 else "#25303a"
                    c.create_line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], fill=col)
        for v, name, col in (((1, 0, 0), "X", "#ff6b6b"), ((0, 1, 0), "Y", "#51cf66"), ((0, 0, 1), "Z", "#4dabf7")):
            q = r.get("quat") if mode == "attitude" else None
            if q and any(q):
                v = S.apply(_quat_to_matrix(q), v)
            x, y, d = self._project(v, az)
            c.create_line(cx, cy, cx + x * rad, cy + y * rad, fill=col, width=3 if d >= 0 else 2, arrow="last")
            c.create_text(cx + x * rad * 1.12, cy + y * rad * 1.12, text=name, fill=col, font=("TkDefaultFont", 10, "bold"))
        if mode == "sphere":
            g = r.get("accel") or [0, 0, 0]; n = math.sqrt(sum(v * v for v in g)) or 1.0
            x, y, d = self._project([v / n for v in g], az)
            c.create_line(cx, cy, cx + x * rad, cy + y * rad, fill="#ffd43b", width=3, arrow="last", dash=(4, 3))
            c.create_text(cx + x * rad * 1.15, cy + y * rad * 1.15, text="g", fill="#ffd43b", font=("TkDefaultFont", 10, "bold"))
            for k, (pt, name) in enumerate(self._view_data.get("points", [])):
                n = math.sqrt(sum(v * v for v in pt)) or 1.0
                x, y, d = self._project([v / n for v in pt], az)
                col = SIDE_COLORS[k % len(SIDE_COLORS)]; rr = 7 if d >= 0 else 5
                c.create_oval(cx + x * rad - rr, cy + y * rad - rr, cx + x * rad + rr, cy + y * rad + rr, fill=col, outline="white" if d >= 0 else "")
                c.create_text(cx + x * rad + 10, cy + y * rad - 10, text=name, fill=col, anchor="w", font=("TkFixedFont", 8))
            c.create_text(8, h - 8, anchor="sw", text="%d of 6 captured" % len(self._view_data.get("points", [])), fill="#adb5bd", font=("TkFixedFont", 9))
        else:
            rpy = r.get("rpy", (0, 0, 0))
            c.create_text(8, 6, anchor="nw", text="attitude  roll %+.1f  pitch %+.1f  yaw %+.1f" % tuple(rpy), fill="#adb5bd", font=("TkFixedFont", 9))

    def _draw_level(self, r, cx, cy, R):
        c = self.view
        for k, f in enumerate((1.0, 0.66, 0.33)):
            c.create_oval(cx - R * f, cy - R * f, cx + R * f, cy + R * f, outline="#3a4a5a" if k else "#6c7a89", width=1)
        c.create_line(cx - R, cy, cx + R, cy, fill="#3a4a5a"); c.create_line(cx, cy - R, cx, cy + R, fill="#3a4a5a")
        for deg, f in ((1, 0.33), (3, 0.66), (5, 1.0)):
            c.create_text(cx + R * f + 2, cy - 8, text="%d\u00b0" % deg, fill="#6c7a89", anchor="w", font=("TkFixedFont", 8))
        rpy = r.get("rpy", (0, 0, 0)); roll, pitch = rpy[0], rpy[1]
        scale = R / 5.0                                                  # 5 degrees to the outer ring
        bx = cx + max(-R, min(R, roll * scale)); by = cy - max(-R, min(R, pitch * scale))
        within = abs(roll) < 1.0 and abs(pitch) < 1.0
        c.create_oval(bx - 14, by - 14, bx + 14, by + 14, fill="#51cf66" if within else "#ffd43b", outline="white", width=2)
        c.create_text(cx, cy + R + 16, text="bubble level   roll %+.2f\u00b0  pitch %+.2f\u00b0   %s" % (roll, pitch, "level" if within else "tilted"), fill="#e9ecef", font=("TkFixedFont", 9))
        tag = self._view_data.get("label")
        if tag:
            c.create_text(8, 6, anchor="nw", text=tag, fill="#adb5bd", font=("TkFixedFont", 9))

    def _draw_gyro(self, w, h):
        c = self.view
        traces = self._view_data.get("traces", [[], [], []]); bias = self._view_data.get("bias")
        rows = 3; rh = (h - 24) / rows
        c.create_text(8, 6, anchor="nw", text=self._view_data.get("label", "gyro rate while holding still (rad/s)"), fill="#adb5bd", font=("TkFixedFont", 9))
        for i, (name, col) in enumerate((("X", "#ff6b6b"), ("Y", "#51cf66"), ("Z", "#4dabf7"))):
            top = 24 + i * rh; mid = top + rh / 2
            c.create_line(40, mid, w - 8, mid, fill="#3a4a5a")
            c.create_text(8, mid, anchor="w", text=name, fill=col, font=("TkDefaultFont", 10, "bold"))
            tr = traces[i] if i < len(traces) else []
            if len(tr) > 1:
                amp = max(0.02, max(abs(v) for v in tr) * 1.2)
                pts = []
                for k, v in enumerate(tr):
                    pts += [40 + (w - 48) * k / max(1, len(tr) - 1), mid - (v / amp) * (rh / 2 - 4)]
                c.create_line(*pts, fill=col, width=1)
                if bias:
                    yb = mid - (bias[i] / amp) * (rh / 2 - 4)
                    c.create_line(40, yb, w - 8, yb, fill="white", dash=(3, 3))
                    c.create_text(w - 10, yb - 8, anchor="e", text="bias %+.4f" % bias[i], fill="white", font=("TkFixedFont", 8))
                c.create_text(w - 10, top + 8, anchor="ne", text="\u00b1%.3f" % amp, fill="#6c7a89", font=("TkFixedFont", 8))

    def _draw_horizon(self, roll, pitch):
        c = self.horizon; c.delete("all"); w, h = 220, 140; cx, cy = w / 2, h / 2
        ph = cy + pitch * 1.5
        a = math.radians(roll); dx, dy = math.cos(a) * 200, math.sin(a) * 200
        c.create_polygon(cx - dx, ph - dy, cx + dx, ph + dy, cx + dx, ph + dy + 300, cx - dx, ph - dy + 300, fill="#6b4f2a", outline="")
        c.create_polygon(cx - dx, ph - dy, cx + dx, ph + dy, cx + dx, ph + dy - 300, cx - dx, ph - dy - 300, fill="#2f6fb0", outline="")
        c.create_line(cx - dx, ph - dy, cx + dx, ph + dy, fill="white", width=2)
        c.create_line(cx - 30, cy, cx - 8, cy, fill="#ffd43b", width=3); c.create_line(cx + 8, cy, cx + 30, cy, fill="#ffd43b", width=3)
        c.create_oval(cx - 3, cy - 3, cx + 3, cy + 3, fill="#ffd43b", outline="")
        c.create_text(6, 6, anchor="nw", text="roll %+.1f  pitch %+.1f" % (roll, pitch), fill="#e9ecef", font=("TkFixedFont", 9))

    # ------------------------------------------------------------------ workers
    def _run(self, fn, what, quiet=False):
        """fn runs on a worker thread with the current IMU; it returns a text for the data panel or raises. Never blocks the window."""
        if self.cur is None:
            if not quiet:
                self.app.log("sensors: no IMU selected")
            return
        if self._busy:
            self.app.log("sensors: busy (%s)" % self._busy); return
        self._busy = what; self.lbl_busy.configure(text=what + " ...")
        imu = self.cur
        def work():
            try:
                text = fn(imu)
                self.app.ui_call(self._done, text, None)
            except Exception as e:
                self.app.ui_call(self._done, None, "%s: %s" % (what, e))
        threading.Thread(target=work, daemon=True).start()

    def _done(self, text, err):
        self._busy = False; self.lbl_busy.configure(text="")
        if err:
            self.app.log("sensors: " + err); self._put("ERROR " + err)
        elif text:
            self._put(text)

    def _put(self, text):
        self.txt.delete("1.0", "end"); self.txt.insert("1.0", text)

    @staticmethod
    def _fmt_matrix(m, title):
        return title + "\n" + "\n".join("  " + " ".join("%+8.4f" % v for v in row) for row in m)

    def _do_identify(self, imu):
        ident = imu.identity() if getattr(imu, "kind", "") != "vn100_serial" else {"serial": imu.serial, "firmware": imu.firmware}
        def put():
            for k, x in enumerate(self.imus):
                if x is imu:
                    vals = list(self.tree.item(str(k), "values")); vals[5] = str(ident.get("serial") or "-"); vals[6] = str(ident.get("firmware") or "-")
                    self.tree.item(str(k), values=vals)
        self.app.ui_call(put)
        return None

    def _do_read(self, imu):
        rf = imu.read_ref_frame(); gain, bias = imu.read_gyro_cal()
        self.app.log("sensors: read the IMU's stored calibration (%s)" % imu.host)
        return self._fmt_matrix(rf, "Mount orientation (reference frame) stored in the IMU") + "\n\n" + self._fmt_matrix(gain, "Gyro gain") + \
            "\nGyro bias  " + " ".join("%+8.5f" % v for v in bias) + " rad/s"

    def _do_verify(self, imu):
        ok = imu.verify_ref_frame()
        self.app.log("sensors: verify %s" % ("done" if ok else "did not complete"))
        return "Verify: the firmware compared the IMU's reference frame with the board's copy; see the faults line (mismatch / missing clear when they agree)."

    def _do_mount(self, imu):
        name = self.v_mount.get(); R = S.MOUNT_ORIENTATIONS[name]
        ok = imu.write_ref_frame(R)
        self.app.log("sensors: mount orientation %s written to %s (%s)" % (name, imu.host, "stored" if ok else "no confirmation from the firmware"))
        return self._fmt_matrix(R, "Mount orientation %s written to the IMU" % name)

    def _do_level(self, imu):
        self.app.ui_call(self._set_view, "level", {"label": "level horizon: the bubble is the tilt the IMU reads on a level surface"})
        samples = self._capture(imu, 1.5)
        g = [sum(s["accel"][i] for s in samples) / len(samples) for i in range(3)]
        before = S._rpy_from_gravity(g)
        trim = S.level_trim(g)
        cur = imu.read_ref_frame()
        new = S._mul(trim, cur)
        ok = imu.write_ref_frame(new)
        time.sleep(0.3)
        aft = self._capture(imu, 0.5)
        after = S._rpy_from_gravity([sum(s["accel"][i] for s in aft) / max(1, len(aft)) for i in range(3)])
        self.app.log("sensors: level horizon trim written (%s)" % ("stored" if ok else "no confirmation"))
        self.app.ui_call(self._set_view, "level", {"label": "level horizon: before roll %+.2f pitch %+.2f, after roll %+.2f pitch %+.2f" % (before[0], before[1], after[0], after[1])})
        return self._fmt_matrix(trim, "Level trim") + "\n\n" + self._fmt_matrix(new, "New reference frame written to the IMU")

    @staticmethod
    def _capture(imu, seconds, progress=None, on_sample=None):
        out = []; t0 = time.monotonic()
        while time.monotonic() - t0 < seconds:
            s = imu.read(); out.append(s); time.sleep(0.02)
            if on_sample:
                on_sample(s)
            if progress:
                progress(min(1.0, (time.monotonic() - t0) / seconds))
        return out

    def _gyro_point(self, g):
        tr = self._view_data.setdefault("traces", [[], [], []])
        for i in range(3):
            tr[i].append(g[i])
            if len(tr[i]) > 400:
                del tr[i][0]

    def _set_view(self, mode, data=None):
        self._view_mode = mode; self._view_data = dict(data or {})

    # ------------------------------------------------------------------ the two wizards (panels, not windows)
    def _wizard_clear(self):
        for w in self.wiz.winfo_children():
            w.destroy()
        self._view_mode = "attitude"; self._view_data = {}

    def _start_six_sides(self):
        if self.cur is None or self._busy:
            return
        self._wizard_clear()
        state = {"i": 0, "measured": []}
        self._view_mode = "sphere"; self._view_data = {"points": []}
        ttk.Label(self.wiz, text="Orientation calibration: place the robot as asked, keep it still, press Capture. Six placements.", wraplength=420, justify="left").pack(anchor="w")
        lbl = ttk.Label(self.wiz, text="", font=("TkDefaultFont", 11, "bold")); lbl.pack(anchor="w", pady=(4, 0))
        pb = ttk.Progressbar(self.wiz, length=300, mode="determinate", maximum=1.0); pb.pack(anchor="w", pady=2)
        sides = ttk.Label(self.wiz, text="", foreground=MUTED); sides.pack(anchor="w")
        btns = ttk.Frame(self.wiz); btns.pack(anchor="w", pady=4)
        def show():
            if state["i"] < len(S.SIX_SIDES):
                name, instr, _ = S.SIX_SIDES[state["i"]]
                lbl.configure(text="%d of 6: %s" % (state["i"] + 1, instr))
            sides.configure(text="done: " + ", ".join(n for n, _, _ in S.SIX_SIDES[:state["i"]]))
        def capture():
            if self._busy:
                return
            imu = self.cur; self._busy = "capturing"; self.lbl_busy.configure(text="hold still ...")
            def work():
                try:
                    samples = self._capture(imu, 2.0, lambda f: self.app.ui_call(pb.configure, {"value": f}))
                    still = S.stillness([s["gyro"] for s in samples])
                    g = [sum(s["accel"][i] for s in samples) / len(samples) for i in range(3)]
                    def after():
                        self._busy = False; self.lbl_busy.configure(text="")
                        if still > 0.05:
                            self.app.log("sensors: moved during the capture (%.3f rad/s), try again" % still); return
                        state["measured"].append(g); state["i"] += 1; pb.configure(value=0)
                        self._view_data.setdefault("points", []).append((g, S.SIX_SIDES[state["i"] - 1][0]))
                        if state["i"] >= len(S.SIX_SIDES):
                            finish()
                        else:
                            show()
                    self.app.ui_call(after)
                except Exception as e:
                    self.app.ui_call(self._done, None, "capture: %s" % e)
            threading.Thread(target=work, daemon=True).start()
        def finish():
            expected = [e for _, _, e in S.SIX_SIDES]
            try:
                R = S.fit_rotation(state["measured"], expected)
            except Exception as e:
                self._put("fit failed: %s" % e); return
            resid = max(math.sqrt(sum((a - b) ** 2 for a, b in zip(S.apply(R, m), e))) for m, e in zip(state["measured"], expected))
            self._put(self._fmt_matrix(R, "Fitted mount orientation (residual %.3f m/s², rotation %s)" % (resid, "ok" if S.is_rotation(R) else "NOT a rotation")))
            lbl.configure(text="Done. Write it to the IMU?")
            for w in btns.winfo_children():
                w.destroy()
            ttk.Button(btns, text="Write to IMU", command=lambda: self._run(lambda imu: (imu.write_ref_frame(R), self._fmt_matrix(R, "Written to the IMU"))[1], "writing the fitted orientation")).pack(side="left")
            ttk.Button(btns, text="Discard", command=self._wizard_clear).pack(side="left", padx=4)
        ttk.Button(btns, text="Capture", command=capture).pack(side="left")
        ttk.Button(btns, text="Cancel", command=self._wizard_clear).pack(side="left", padx=4)
        show()

    def _start_gyro(self):
        if self.cur is None or self._busy:
            return
        self._wizard_clear()
        self._view_mode = "gyro"; self._view_data = {"traces": [[], [], []]}
        ttk.Label(self.wiz, text="Gyroscope calibration: leave the robot completely still for 5 seconds.", wraplength=420, justify="left").pack(anchor="w")
        pb = ttk.Progressbar(self.wiz, length=300, mode="determinate", maximum=1.0); pb.pack(anchor="w", pady=4)
        btns = ttk.Frame(self.wiz); btns.pack(anchor="w")
        def start():
            imu = self.cur; self._busy = "gyro capture"; self.lbl_busy.configure(text="hold still ...")
            def work():
                try:
                    samples = self._capture(imu, 5.0, lambda f: self.app.ui_call(pb.configure, {"value": f}), on_sample=lambda s: self.app.ui_call(self._gyro_point, s["gyro"]))
                    gy = [s["gyro"] for s in samples]; still = S.stillness(gy); bias = S.gyro_bias(gy)
                    def after():
                        self._busy = False; self.lbl_busy.configure(text="")
                        self._view_data["bias"] = list(bias); self._view_data["label"] = "gyro rate held still: the dashed lines are the bias to store"
                        if still > 0.05:
                            self._put("moved during the capture (%.3f rad/s peak to peak); try again" % still); return
                        self._put("Gyro bias  %s rad/s  (stillness %.4f)" % (" ".join("%+8.5f" % v for v in bias), still))
                        for w in btns.winfo_children():
                            w.destroy()
                        gain = [[1.0 if i == j else 0.0 for j in range(3)] for i in range(3)]
                        ttk.Button(btns, text="Write to IMU", command=lambda: self._run(lambda imu: (imu.write_gyro_cal(gain, bias), "Gyro bias written to the IMU: %s" % (" ".join("%+8.5f" % v for v in bias)))[1], "writing the gyro bias")).pack(side="left")
                        ttk.Button(btns, text="Discard", command=self._wizard_clear).pack(side="left", padx=4)
                    self.app.ui_call(after)
                except Exception as e:
                    self.app.ui_call(self._done, None, "gyro capture: %s" % e)
            threading.Thread(target=work, daemon=True).start()
        ttk.Button(btns, text="Start", command=start).pack(side="left")
        ttk.Button(btns, text="Cancel", command=self._wizard_clear).pack(side="left", padx=4)
