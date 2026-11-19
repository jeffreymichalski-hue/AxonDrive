"""The IMU recorder behind the Analyze window's IMU view: samples one IMU (a board's, a VN-100 on USB, the simulated one), works out
the channels the operator plots and keeps them in a two-minute history with the same window / span / CSV interface as a motor master's,
so the Analyze page plots them with its strip chart. Standard library only, no Tk: a thread samples, the page reads.

The channels, from one reading (rpy as the IMU reports it, accel, gyro) and the reference frame the IMU stores:
- attitude, zero corrected: pitch / roll / yaw as the IMU reports them - through the reference frame it stores, which holds the
  accelerometer calibration and the zero attitude (tare)
- attitude, calibrated but not zeroed: the reported attitude with the zero taken back out, when the frame the accelerometer
  calibration wrote is known (the Sensors page records it); otherwise the same as the raw attitude
- attitude, raw: in the sensor's own axes, nothing stored applied (R_raw = R_reported * C, C the stored frame)
- acceleration and rate as read; the g force per axis and of the vector, gravity included (the accelerometer's reading in g: 1 g on z
  at rest, with the sign the sensor uses) and gravity removed (the linear part: 0 at rest - the shaker table's figure); the linear acceleration in the world frame
  (x forward, y right, z down), its integral the velocity and that one's integral the position: a strapdown dead reckoning from the
  reported attitude, with the bias measured over the first half second after a Reset (hold the IMU still then), which drifts as any
  such estimate does - Reset it before a run
- statistics (instantaneous, minimum, maximum, average) of the g forces since the last Reset.
"""
import csv
import math
import threading
import time
from collections import deque
from itertools import islice
from typing import Dict, List, Optional

from . import sensors as S

BIAS_S = 0.5                         # the linear acceleration is averaged this long after a Reset and taken as the bias
KEEP_S = 120.0                       # seconds of history kept
RATE_HZ = 100.0                      # sampling rate of the thread (an IMU that repeats a sample is not recorded twice)

# (name, label, unit, group), in the order the page lists them
CHANNELS = [
    ("att_pitch_deg", "Pitch, zero corrected", "deg", "Attitude, zero corrected (as the IMU reports)"),
    ("att_roll_deg", "Roll, zero corrected", "deg", "Attitude, zero corrected (as the IMU reports)"),
    ("att_yaw_deg", "Yaw, zero corrected", "deg", "Attitude, zero corrected (as the IMU reports)"),
    ("cal_pitch_deg", "Pitch, calibrated, not zeroed", "deg", "Attitude, calibrated, not zeroed"),
    ("cal_roll_deg", "Roll, calibrated, not zeroed", "deg", "Attitude, calibrated, not zeroed"),
    ("cal_yaw_deg", "Yaw, calibrated, not zeroed", "deg", "Attitude, calibrated, not zeroed"),
    ("raw_pitch_deg", "Pitch, raw (sensor axes)", "deg", "Attitude, raw (the sensor's own axes, nothing stored applied)"),
    ("raw_roll_deg", "Roll, raw (sensor axes)", "deg", "Attitude, raw (the sensor's own axes, nothing stored applied)"),
    ("raw_yaw_deg", "Yaw, raw (sensor axes)", "deg", "Attitude, raw (the sensor's own axes, nothing stored applied)"),
    ("acc_x", "Acceleration x (as read)", "m/s²", "Acceleration and rate, as read"),
    ("acc_y", "Acceleration y (as read)", "m/s²", "Acceleration and rate, as read"),
    ("acc_z", "Acceleration z (as read)", "m/s²", "Acceleration and rate, as read"),
    ("rate_x", "Rate x", "deg/s", "Acceleration and rate, as read"),
    ("rate_y", "Rate y", "deg/s", "Acceleration and rate, as read"),
    ("rate_z", "Rate z", "deg/s", "Acceleration and rate, as read"),
    ("g_x", "G force x (as read, gravity included)", "g", "G force, gravity included (the accelerometer's reading in g)"),
    ("g_y", "G force y (as read, gravity included)", "g", "G force, gravity included (the accelerometer's reading in g)"),
    ("g_z", "G force z (as read, gravity included)", "g", "G force, gravity included (the accelerometer's reading in g)"),
    ("g_vec", "G force vector (as read, gravity included)", "g", "G force, gravity included (the accelerometer's reading in g)"),
    ("gl_x", "G force x (gravity removed)", "g", "G force, gravity removed (the linear part: the shaker's figure)"),
    ("gl_y", "G force y (gravity removed)", "g", "G force, gravity removed (the linear part: the shaker's figure)"),
    ("gl_z", "G force z (gravity removed)", "g", "G force, gravity removed (the linear part: the shaker's figure)"),
    ("gl_vec", "G force vector (gravity removed)", "g", "G force, gravity removed (the linear part: the shaker's figure)"),
    ("lin_x", "Linear acceleration x (world)", "m/s²", "Linear acceleration, world frame (x forward, y right, z down)"),
    ("lin_y", "Linear acceleration y (world)", "m/s²", "Linear acceleration, world frame (x forward, y right, z down)"),
    ("lin_z", "Linear acceleration z (world)", "m/s²", "Linear acceleration, world frame (x forward, y right, z down)"),
    ("vel_x", "Velocity estimate x", "m/s", "Velocity estimate, world frame (integrated: drifts, Reset before a run)"),
    ("vel_y", "Velocity estimate y", "m/s", "Velocity estimate, world frame (integrated: drifts, Reset before a run)"),
    ("vel_z", "Velocity estimate z", "m/s", "Velocity estimate, world frame (integrated: drifts, Reset before a run)"),
    ("pos_x", "Position estimate x", "m", "Position estimate, world frame (3-D track; integrated twice: drifts)"),
    ("pos_y", "Position estimate y", "m", "Position estimate, world frame (3-D track; integrated twice: drifts)"),
    ("pos_z", "Position estimate z", "m", "Position estimate, world frame (3-D track; integrated twice: drifts)"),
]
NAMES = [c[0] for c in CHANNELS]
BY_NAME = {c[0]: {"name": c[0], "label": c[1], "unit": c[2], "group": c[3]} for c in CHANNELS}
GROUPS = []
for _c in CHANNELS:
    if _c[3] not in GROUPS:
        GROUPS.append(_c[3])
PRESETS = {"Attitude": ("att_pitch_deg", "att_roll_deg", "att_yaw_deg", "raw_pitch_deg", "raw_roll_deg", "raw_yaw_deg"),
           "G force": ("g_x", "g_y", "g_z", "g_vec"),
           "G linear": ("gl_x", "gl_y", "gl_z", "gl_vec"),
           "Velocity": ("vel_x", "vel_y", "vel_z"),
           "Track": ("pos_x", "pos_y", "pos_z")}
STAT_AXES = (("x", "X"), ("y", "Y"), ("z", "Z"), ("vec", "Vector"))


def describe(name):
    return BY_NAME.get(name, {"name": name, "label": name, "unit": "", "group": "Other"})


def catalog(names=None):
    """{group: [describe(name), ...]} in the page's order."""
    names = set(names or NAMES)
    out = {}
    for c in CHANNELS:
        if c[0] in names:
            out.setdefault(c[3], []).append(BY_NAME[c[0]])
    return out


def preset(name):
    return list(PRESETS.get(name, ()))


class Stat:
    """Running minimum, maximum and mean, with the last value."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.n = 0; self.last = float("nan"); self.min = float("nan"); self.max = float("nan"); self.sum = 0.0

    def add(self, v):
        if v != v:
            return
        self.last = v
        if self.n == 0:
            self.min = self.max = v
        else:
            self.min = min(self.min, v); self.max = max(self.max, v)
        self.sum += v; self.n += 1

    @property
    def mean(self):
        return self.sum / self.n if self.n else float("nan")

    def as_dict(self):
        return {"now": self.last, "min": self.min, "max": self.max, "mean": self.mean, "n": self.n}


class History:
    """A ring of time stamps and one column per channel, aligned; the window / tail / span / CSV interface of a master's history,
    so the Analyze page plots an IMU as it plots a motor."""

    def __init__(self, names, keep_s=KEEP_S, rate_hz=RATE_HZ):
        self.n = int(keep_s * rate_hz) + 10
        self.t = deque(maxlen=self.n)
        self.cols = {k: deque(maxlen=self.n) for k in names}
        self.lock = threading.Lock()
        self.count = 0

    def append(self, t, values: Dict[str, float]):
        with self.lock:
            self.t.append(t); self.count += 1
            for k, d in self.cols.items():
                v = values.get(k, float("nan"))
                d.append(float(v) if v is not None else float("nan"))

    def clear(self):
        with self.lock:
            self.t.clear()
            for d in self.cols.values():
                d.clear()

    def tail(self, names, n):
        with self.lock:
            total = len(self.t); n = max(0, min(int(n), total)); start = total - n
            ts = list(islice(self.t, start, total))
            cols = {}
            for k in names:
                d = self.cols.get(k)
                cols[k] = list(islice(d, max(0, len(d) - n), len(d))) if d is not None else []
        return ts, cols

    def rate(self):
        with self.lock:
            if len(self.t) > 10:
                return max(5.0, (len(self.t) - 1) / max(1e-3, self.t[-1] - self.t[0]))
        return RATE_HZ

    def window(self, names, t_end_offset_s, window_s, max_points=1200):
        """(t_rel, {name: values}) for the window ending t_end_offset_s before the newest sample, decimated by min/max pairs."""
        need = int((window_s + max(0.0, t_end_offset_s)) * self.rate()) + 40
        ts, cols = self.tail(names, need)
        if not ts:
            return [], {k: [] for k in names}
        t_end = ts[-1] - t_end_offset_s; t_start = t_end - window_s
        i0 = max(0, next((i for i, t in enumerate(ts) if t >= t_start), len(ts)))
        i1 = max(i0, next((i for i, t in enumerate(ts) if t > t_end), len(ts)))
        if i1 - i0 > max_points:
            step = max(1, (i1 - i0) // (max_points // 2)); idx = []
            for s in range(i0, i1, step):
                seg = range(s, min(s + step, i1)); idx.extend((min(seg), max(seg)))
            tr = [ts[i] - ts[-1] for i in idx]; out = {}
            for k in names:
                c = cols[k]; vals = []
                for s in range(i0, i1, step):
                    seg = [c[i] for i in range(s, min(s + step, i1)) if i < len(c) and c[i] == c[i]]
                    vals.extend((min(seg), max(seg)) if seg else (float("nan"), float("nan")))
                out[k] = vals
            return tr, out
        tr = [ts[i] - ts[-1] for i in range(i0, i1)]
        return tr, {k: [cols[k][i] if i < len(cols[k]) else float("nan") for i in range(i0, i1)] for k in names}

    def span_s(self):
        with self.lock:
            return (self.t[-1] - self.t[0]) if len(self.t) > 1 else 0.0

    def newest_t(self):
        with self.lock:
            return self.t[-1] if self.t else None

    def last(self, names):
        with self.lock:
            return {k: (self.cols[k][-1] if self.cols.get(k) else float("nan")) for k in names}

    def save_csv(self, path, names=None):
        with self.lock:
            ts = list(self.t); keys = [k for k in (names or NAMES) if k in self.cols]
            cols = {k: list(self.cols[k]) for k in keys}
        with open(path, "w", newline="") as fh:
            w = csv.writer(fh); w.writerow(["t_s"] + keys)
            t0 = ts[0] if ts else 0.0
            for i, t in enumerate(ts):
                w.writerow(["%.4f" % (t - t0)] + [("%.6g" % cols[k][i]) if i < len(cols[k]) and cols[k][i] == cols[k][i] else "" for k in keys])
        return len(ts)


class ImuTrack:
    """Samples one IMU on a thread and keeps the channels. imu: anything with read() -> {"ok", "rpy", "accel", "gyro", ...} and
    read_ref_frame(); sign: +1 when the IMU reports gravity, -1 the specific force (None: from the kind, checked near level);
    cal_frame: the reference frame the accelerometer calibration stored (None: the calibrated attitude equals the raw one)."""

    def __init__(self, imu, sign=None, cal_frame=None, keep_s=KEEP_S, rate_hz=RATE_HZ, log=None):
        self.imu = imu; self.kind = getattr(imu, "kind", ""); self.log = log or (lambda *a: None)
        self.sign = sign; self._sign_checked = sign is not None
        self.cal_frame = [row[:] for row in cal_frame] if cal_frame else None
        self.ref_frame = None; self._ref_t = 0.0
        self.hist = History(NAMES, keep_s, rate_hz); self.rate_hz = rate_hz
        self.stats = {k: Stat() for k in ("g_x", "g_y", "g_z", "g_vec", "gl_x", "gl_y", "gl_z", "gl_vec")}
        self.vel = [0.0, 0.0, 0.0]; self.pos = [0.0, 0.0, 0.0]
        self.bias = [0.0, 0.0, 0.0]; self._bias_acc = [0.0, 0.0, 0.0]; self._bias_n = 0; self._bias_until = None
        self.t0 = None; self.reset_t = None; self._last_t = None; self._last_id = None
        self.samples = 0; self.running = False; self.ok = False; self.error = ""
        self._stop = threading.Event(); self._thread = None

    # ---- control
    def start(self):
        if self.running:
            return
        if hasattr(self.imu, "quat_period"):                                # a VN-100 on USB: its register reads drop the stream's backlog, so while recording
            self._quat_period = self.imu.quat_period; self.imu.quat_period = 30.0   # the quaternion is read seldom (the attitude comes with every line)
        self._stop.clear(); self.running = True
        self._thread = threading.Thread(target=self._loop, name="imu-track", daemon=True); self._thread.start()

    def stop(self):
        self._stop.set(); self.running = False
        if hasattr(self.imu, "quat_period") and getattr(self, "_quat_period", None) is not None:
            self.imu.quat_period = self._quat_period

    def reset(self, now=None):
        """Velocity and position back to zero, the g-force statistics cleared, the bias measured anew: hold the IMU still for half a second."""
        now = time.monotonic() if now is None else now
        self.vel = [0.0, 0.0, 0.0]; self.pos = [0.0, 0.0, 0.0]
        self.bias = [0.0, 0.0, 0.0]; self._bias_acc = [0.0, 0.0, 0.0]; self._bias_n = 0; self._bias_until = now + BIAS_S
        for st in self.stats.values():
            st.reset()
        self.reset_t = now
        if self.running:
            self._ref_t = 0.0                                               # the thread rereads the stored frame (a calibration or zero may have changed it)

    def set_cal_frame(self, m):
        self.cal_frame = [row[:] for row in m] if m else None

    def refresh_ref_frame(self):
        try:
            self.ref_frame = self.imu.read_ref_frame()
        except Exception as e:
            self.error = "reference frame: %s" % e
        self._ref_t = time.monotonic()

    # ---- the thread
    def _loop(self):
        period = 1.0 / self.rate_hz
        self.refresh_ref_frame()
        if self.reset_t is None:
            self.reset()
        while not self._stop.is_set():
            t = time.monotonic()
            try:
                r = self.imu.read()
                if t - self._ref_t > 60.0:
                    self.refresh_ref_frame()                                # seldom: on a VN-100 on USB a register read costs a few stream lines
                self.feed(t, r)
            except Exception as e:
                self.error = str(e); self.ok = False
            dt = period - (time.monotonic() - t)
            if dt > 0:
                time.sleep(dt)

    # ---- the computation (no thread, no Tk: tests feed it)
    def _sample_id(self, r):
        ts = r.get("timestamp_ns")
        if ts:
            return ("t", ts)                                                # a board's IMU: the sensor's own time stamp
        p = r.get("packets")
        if isinstance(p, (tuple, list)) and p and p[0]:
            return ("p", p[0])                                              # a VN-100 on USB: the lines counted (the simulated IMU counts none: every read is new)
        return None

    def feed(self, t, r) -> Optional[Dict[str, float]]:
        """One reading at time t (monotonic seconds): the channels appended, or None when the reading is not new or not ok."""
        self.ok = bool(r.get("ok"))
        if not self.ok:
            return None
        sid = self._sample_id(r)
        if sid is not None and sid == self._last_id:
            return None                                                     # the IMU has not produced a new sample yet
        self._last_id = sid
        rpy = tuple(float(v) for v in r.get("rpy", (0.0, 0.0, 0.0)))
        acc = [float(v) for v in r.get("accel", [0.0, 0.0, 0.0])]
        gyr = [float(v) for v in r.get("gyro", [0.0, 0.0, 0.0])]
        if not self._sign_checked:
            self.sign = S.GRAVITY_SIGN.get(self.kind, 1)
            if abs(rpy[0]) < 15 and abs(rpy[1]) < 15 and abs(acc[2]) > 0.5 * S.G:
                self.sign = 1 if acc[2] > 0 else -1                        # z reads down while level: what the sensor reports at rest
                self._sign_checked = True
        sign = self.sign or 1
        R = S.rpy_to_matrix(*rpy)                                           # world <- reported body
        C = self.ref_frame
        v = {"att_roll_deg": rpy[0], "att_pitch_deg": rpy[1], "att_yaw_deg": rpy[2],
             "acc_x": acc[0], "acc_y": acc[1], "acc_z": acc[2],
             "rate_x": math.degrees(gyr[0]), "rate_y": math.degrees(gyr[1]), "rate_z": math.degrees(gyr[2])}
        if C is not None:
            raw = S._mul(R, C)                                              # world <- sensor: body = C * sensor
            rr, rp, ry = S.quat_to_rpy(*S.matrix_to_quat(raw))
            v.update({"raw_roll_deg": rr, "raw_pitch_deg": rp, "raw_yaw_deg": ry})
            if self.cal_frame is not None:
                cal = S._mul(raw, S.transpose(self.cal_frame))              # world <- calibrated body (the zero taken back out)
                cr, cp, cy = S.quat_to_rpy(*S.matrix_to_quat(cal))
            else:
                cr, cp, cy = rr, rp, ry
            v.update({"cal_roll_deg": cr, "cal_pitch_deg": cp, "cal_yaw_deg": cy})
        else:
            v.update({"raw_roll_deg": rpy[0], "raw_pitch_deg": rpy[1], "raw_yaw_deg": rpy[2], "cal_roll_deg": rpy[0], "cal_pitch_deg": rpy[1], "cal_yaw_deg": rpy[2]})
        # g force, gravity included: the accelerometer's reading in g, as read (1 g on z at rest, with the sign the sensor uses: a VN-100
        # on USB reports the specific force, -1 g on z; a board's IMU and the simulated one report gravity, +1 g)
        gi = [a / S.G for a in acc]
        f = [-sign * a for a in acc] if sign > 0 else list(acc)             # the specific force either way: -g on z at rest
        v.update({"g_x": gi[0], "g_y": gi[1], "g_z": gi[2], "g_vec": math.sqrt(sum(x * x for x in gi))})
        # the linear acceleration in the world frame: a = R f + g_world (g_world = (0, 0, +G), z down); 0 at rest
        fw = S.apply(R, f)
        lin = [fw[0], fw[1], fw[2] + S.G]
        if self._bias_until is not None:
            if t <= self._bias_until:
                for i in range(3):
                    self._bias_acc[i] += lin[i]
                self._bias_n += 1
                if self._bias_n:
                    self.bias = [a / self._bias_n for a in self._bias_acc]
            else:
                self._bias_until = None
        lin = [lin[i] - self.bias[i] for i in range(3)]
        gl = [x / S.G for x in lin]
        v.update({"lin_x": lin[0], "lin_y": lin[1], "lin_z": lin[2], "gl_x": gl[0], "gl_y": gl[1], "gl_z": gl[2], "gl_vec": math.sqrt(sum(x * x for x in gl))})
        # dead reckoning
        if self._last_t is not None and 0.0 < t - self._last_t < 1.0:
            dt = t - self._last_t
            for i in range(3):
                self.vel[i] += lin[i] * dt
                self.pos[i] += self.vel[i] * dt
        self._last_t = t
        v.update({"vel_x": self.vel[0], "vel_y": self.vel[1], "vel_z": self.vel[2], "pos_x": self.pos[0], "pos_y": self.pos[1], "pos_z": self.pos[2]})
        for k, st in self.stats.items():
            st.add(v[k])
        if self.t0 is None:
            self.t0 = t
        self.hist.append(t, v); self.samples += 1
        return v

    # ---- what the page reads
    def stat_table(self):
        """{"g": {axis: {now, min, max, mean}}, "gl": {...}} for X, Y, Z and the vector."""
        return {"g": {ax: self.stats["g_" + ax].as_dict() for ax, _ in STAT_AXES}, "gl": {ax: self.stats["gl_" + ax].as_dict() for ax, _ in STAT_AXES}}

    def track(self, seconds):
        """The position estimate over the last seconds: [(x, y, z), ...], at most a few hundred points."""
        tr, ser = self.hist.window(["pos_x", "pos_y", "pos_z"], 0.0, seconds, max_points=600)
        return [(x, y, z) for x, y, z in zip(ser["pos_x"], ser["pos_y"], ser["pos_z"]) if x == x and y == y and z == z]

    def history_window(self, names, t_end_offset_s, window_s, max_points=1200):
        return self.hist.window(names, t_end_offset_s, window_s, max_points)

    def history_span_s(self):
        return self.hist.span_s()

    def save_history_csv(self, path, names=None):
        return self.hist.save_csv(path, names)
