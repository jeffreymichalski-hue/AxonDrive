"""Track and signal repeatability over the runs of a test (0.8.98): the Analyze page's Repeatability tab.

The question it answers: does the rig do the same thing every time? The material is what every test run leaves in its folder under
test_results/ (0.8.97): the tracks the test saved (<run>_<label>_track_<NNN>.<ext>), the motors' telemetry (<run>_<motor>_monitor_<NNN>.csv)
and the IMUs' samples (<run>_imu_monitor_<NNN>.csv for the test's IMU, <run>_imu_<kind>_<serial>_monitor_<NNN>.csv for any other;
0.8.104: the report's "imus" says which IMU each is, the table names them, and two IMUs of a run are compared with each other). The last n runs of the same test (the one shown and the n-1 before it, n 5 by
default) are compared signal by signal and track by track.

The metric, the same for a signal and for a track: every run's curve is put on one time base - time since the file's first row, which
is the test's start for the monitor files and the step's clear for a track, so the runs line up by the test's own sequence - and
resampled at RESAMPLE_HZ over the time all runs have in common. The MEAN curve over the runs is the reference, and each run's
deviation from it is measured as an RMS and a maximum: for a signal in the signal's unit, for a track as the 3-D distance between the
run's point and the mean path's point at the same time, mm. The repeatability of the signal is the RMS of all the runs' deviations
pooled (how far a run strays from the others on average) and the largest single deviation (the worst moment of the worst run);
beside it the spread (sample standard deviation over the runs) of each run's maximum, minimum and mean, which says whether the runs
differ in level rather than in timing. A signal that never moves (range below a small fraction of its scale) is left out of the
table, and the units are read from the column names where they carry them (__m__, __rad__, __mps__, __n__, __nm__, __a__, __v__).

Standard library only; nothing here touches a motor."""
import csv
import json
import math
import os
import re
from typing import Dict, List, Optional, Sequence, Tuple

RESAMPLE_HZ = 20.0
DEFAULT_RUNS = 5

# the monitor signals worth comparing (the motor CSV carries a hundred columns, most of them flags and raw counts): the unit-named
# copies, one per quantity, and the IMU's attitude, rates, g force, velocity and position
MOTOR_SIGNALS = ("actuator__position__m__fxp", "actuator__position__rad__fxp", "js__joint__position__rad__fxp", "actuator__velocity__mps__fxp",
                 "actuator__velocity__radps__fxp", "actuator__effort__n__fxp", "actuator__effort__nm__fxp", "js__joint__effort__nm__fxp",
                 "motor__effort__a__fxp", "motor__effortDes__a__fxp", "motor__voltage__v__fxp", "vbus_current__a__fxp", "motor__velocity__radps__fxp",
                 "cmd:cmd__actuator__position__m__fxp", "cmd:cmd__actuator__position__rad__fxp", "cmd:cmd__joint__position__rad__fxp",
                 "actuator__position__fxp_rad", "actuator__velocity__fxp_radps", "actuator__effort__fxp_nm", "cmd:cmd__actuator__position__rad",
                 "cmd:cmd__actuator__effort__fxp_nm")                                                                # the generic names (a rotary's CSV carries no unit-named copies)
IMU_SIGNALS = ("att_pitch", "att_roll", "att_yaw", "rate_x", "rate_y", "rate_z", "acc_x", "acc_y", "acc_z", "g_vec", "gl_vec", "gl_x", "gl_y", "gl_z",
               "vel_x", "vel_y", "vel_z", "pos_x", "pos_y", "pos_z", "drate_pitch", "drate_roll", "drate_yaw", "link_pitch", "link_roll", "link_yaw")
# what two IMUs on the same link are compared on (0.8.104): the link's attitude in the robot frame, which both must report alike
# whatever their mounts and zeros; the size of the angular rate, which is the same anywhere on a rigid link; and the g force
# vectors, which differ where the IMUs sit at different distances from the joints (a difference there is not an error by itself)
COMPARE_SIGNALS = ("link_pitch", "link_roll", "link_yaw", "rate_mag", "g_vec", "gl_vec")
UNITS = {"m": "m", "rad": "rad", "mps": "m/s", "radps": "rad/s", "n": "N", "nm": "N m", "a": "A", "v": "V"}
IMU_UNITS = {"att": "deg", "rate": "deg/s", "acc": "m/s2", "g": "g", "gl": "g", "vel": "m/s", "pos": "m", "drate": "deg/s", "link": "deg"}


class Run:
    """One run of a test: its folder and what it holds."""

    def __init__(self, folder: str, report: Dict, report_path: str):
        self.folder = folder; self.report = report; self.report_path = report_path
        self.test_id = str(report.get("test_id", "")); self.started = str(report.get("started", "")); self.outcome = str(report.get("outcome", ""))
        d = report.get("dut") or {}
        self.serial = str(d.get("serial", "") if isinstance(d, dict) else "")
        m = re.search(r"_(\d{3,})(?:_PASSED|_FAILED)?$", os.path.basename(folder.rstrip("/\\")))
        self.run_no = int(m.group(1)) if m else 0
        self.tracks: Dict[str, str] = {}
        self.monitors: Dict[str, str] = {}
        self.imus: List[Dict] = [dict(e) for e in (report.get("imus") or []) if isinstance(e, dict)]   # 0.8.104: which IMU each imu file is
        base = re.sub(r"_\d{3,}(?:_PASSED|_FAILED)?$", "", os.path.basename(folder.rstrip("/\\")))   # <start stamp>_<serial>: what every file name starts with
        for n in sorted(os.listdir(folder)):
            p = os.path.join(folder, n)
            rest = n[len(base) + 1:] if n.startswith(base + "_") else n
            mt = re.match(r"^(.+)_track_\d+\.(csv|txt|ply|pcd)$", rest)
            mm = re.match(r"^(.+)_monitor_\d+\.csv$", rest)
            if mt:
                self.tracks[mt.group(1)] = p
            elif mm:
                self.monitors[mm.group(1)] = p

    @property
    def label(self) -> str:
        return "run %03d  %s" % (self.run_no, self.started) if self.run_no else self.started

    def is_imu(self, name: str) -> bool:
        return name == "imu" or (name.startswith("imu_") and any(e.get("monitor") == name for e in self.imus))

    def imu_of_monitor(self, name: str) -> Optional[Dict]:
        """The report's entry for an IMU monitor file: "imu" is the test's IMU (the primary), "imu_<kind>_<serial>" another. None for a
        run that did not say (before 0.8.104) and for a motor's file."""
        for e in self.imus:
            if e.get("monitor") == name or (name == "imu" and e.get("primary")):
                return e
        return None

    def imu_of_track(self, name: str) -> Tuple[str, Optional[Dict]]:
        """(the track's label, the IMU it is of): <label>_<kind>_<serial> is another IMU's track, <label> the test's IMU's."""
        for e in self.imus:
            slug = str(e.get("slug", ""))
            if slug and not e.get("primary") and name.endswith("_" + slug):
                return name[:-len(slug) - 1], e
        return name, next((e for e in self.imus if e.get("primary")), None)


def find_runs(results_root: str, test_id: str, up_to: Optional[str] = None, n: int = DEFAULT_RUNS) -> List[Run]:
    """The last n runs of test_id under results_root (one folder per run, 0.8.97), oldest first, ending with the run whose folder or
    report is up_to (None: the newest)."""
    runs = []
    try:
        names = os.listdir(results_root)
    except OSError:
        return []
    for name in names:
        folder = os.path.join(results_root, name)
        if not os.path.isdir(folder):
            continue
        for fn in os.listdir(folder):
            if fn.endswith(".json") and "_report_" in fn:
                try:
                    with open(os.path.join(folder, fn)) as fh:
                        rep = json.load(fh)
                except Exception:
                    continue
                if str(rep.get("test_id", "")) == test_id:
                    runs.append(Run(folder, rep, os.path.join(folder, fn)))
                break
    runs.sort(key=lambda r: (r.started, r.run_no))
    if up_to:
        key = os.path.normpath(up_to if os.path.isdir(up_to) else os.path.dirname(up_to))
        for i, r in enumerate(runs):
            if os.path.normpath(r.folder) == key:
                runs = runs[:i + 1]
                break
    return runs[-max(1, int(n)):]


# ---- loading

def load_track(path: str) -> Tuple[List[float], List[Tuple[float, float, float]]]:
    """(t since the first point, [(x, y, z) mm]) of a track file of any of the four formats."""
    from . import trackfile as TF
    rows, _, _ = TF.load(path)
    return [r[0] for r in rows], [(r[1], r[2], r[3]) for r in rows]


def load_monitor(path: str, wanted: Sequence[str], zero: bool = True) -> Tuple[List[float], Dict[str, List[float]]]:
    """(t since the first row, {signal: values}) for the wanted columns present in a monitor CSV. zero False keeps the file's own
    time (an IMU log's t_s is seconds since the test's start: an IMU connected a few seconds into the run starts later, 0.8.104)."""
    t, cols = [], {}
    with open(path, newline="") as fh:
        r = csv.reader(fh)
        head = None
        for row in r:
            if not row or row[0].startswith("#"):
                continue
            head = row; break
        if head is None:
            return [], {}
        ti = 0
        idx = {name: head.index(name) for name in wanted if name in head}
        cols = {name: [] for name in idx}
        t0 = None
        for row in r:
            if not row or row[0].startswith("#"):
                continue
            try:
                tt = float(row[ti])
            except ValueError:
                continue
            if t0 is None:
                t0 = tt if zero else 0.0
            t.append(tt - t0)
            for name, i in idx.items():
                try:
                    cols[name].append(float(row[i]) if i < len(row) and row[i] != "" else float("nan"))
                except ValueError:
                    cols[name].append(float("nan"))
    return t, cols


def unit_of(signal: str) -> str:
    m = re.search(r"__(m|rad|mps|radps|n|nm|a|v)__", signal) or re.search(r"(?:__fxp_|__)(m|rad|mps|radps|n|nm|a|v)$", signal)
    if m:
        return UNITS[m.group(1)]
    base = signal.split("_")[0]
    return IMU_UNITS.get(base, "")


# ---- the metric

def resample(t: Sequence[float], y: Sequence[float], grid: Sequence[float]) -> List[float]:
    """y at the grid times by linear interpolation (nan where the run has no data)."""
    out = []; j = 0; n = len(t)
    for g in grid:
        while j + 1 < n and t[j + 1] < g:
            j += 1
        if n == 0 or g < t[0] or g > t[-1] or j + 1 >= n:
            out.append(y[j] if n and j < n and abs(t[j] - g) < 1e-9 else float("nan")); continue
        t0, t1 = t[j], t[j + 1]; y0, y1 = y[j], y[j + 1]
        if y0 != y0 or y1 != y1:
            out.append(float("nan")); continue
        out.append(y0 if t1 <= t0 else y0 + (y1 - y0) * (g - t0) / (t1 - t0))
    return out


def _std(vals: Sequence[float]) -> float:
    v = [x for x in vals if x == x]
    if len(v) < 2:
        return 0.0
    m = sum(v) / len(v)
    return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))


def compare_curves(curves: Dict[str, Tuple[Sequence[float], Sequence[Sequence[float]]]], dims: int = 1) -> Optional[Dict]:
    """curves: {run label: (t, [y] or [x, y, z])}. Resamples every run on a common grid over the time all runs share, takes the mean
    curve as the reference and measures each run's deviation from it (the absolute difference for a signal, the 3-D distance for a
    track). Returns None with fewer than two runs or no common time; else a dict with the grid, the mean curve, each run's resampled
    curve and deviation series, and the figures."""
    labels = [k for k in curves if curves[k][0] and len(curves[k][0]) >= 2]
    if len(labels) < 2:
        return None
    t_end = min(curves[k][0][-1] for k in labels)
    if t_end <= 0.0:
        return None
    grid = [i / RESAMPLE_HZ for i in range(int(t_end * RESAMPLE_HZ) + 1)]
    res = {k: [resample(curves[k][0], curves[k][1][d], grid) for d in range(dims)] for k in labels}
    mean = []
    for d in range(dims):
        col = []
        for i in range(len(grid)):
            vals = [res[k][d][i] for k in labels if res[k][d][i] == res[k][d][i]]
            col.append(sum(vals) / len(vals) if vals else float("nan"))
        mean.append(col)
    dev = {}
    for k in labels:
        ser = []
        for i in range(len(grid)):
            if any(res[k][d][i] != res[k][d][i] or mean[d][i] != mean[d][i] for d in range(dims)):
                ser.append(float("nan")); continue
            ser.append(math.sqrt(sum((res[k][d][i] - mean[d][i]) ** 2 for d in range(dims))))
        dev[k] = ser
    per_run = {}
    pooled = []
    for k in labels:
        s = [v for v in dev[k] if v == v]
        pooled.extend(s)
        per_run[k] = {"rms": math.sqrt(sum(v * v for v in s) / len(s)) if s else float("nan"), "max": max(s) if s else float("nan"),
                      "max_at": grid[dev[k].index(max(s))] if s else float("nan")}
        if dims == 1:
            y = [v for v in res[k][0] if v == v]
            per_run[k].update({"ymax": max(y) if y else float("nan"), "ymin": min(y) if y else float("nan"), "ymean": sum(y) / len(y) if y else float("nan")})
    rms = math.sqrt(sum(v * v for v in pooled) / len(pooled)) if pooled else float("nan")
    worst = max(labels, key=lambda k: per_run[k]["max"] if per_run[k]["max"] == per_run[k]["max"] else -1.0)
    out = {"grid": grid, "mean": mean, "curves": res, "dev": dev, "per_run": per_run, "rms": rms, "max": per_run[worst]["max"], "worst": worst,
           "t_common": t_end, "runs": len(labels)}
    if dims == 1:
        out["spread_max"] = _std([per_run[k]["ymax"] for k in labels]); out["spread_min"] = _std([per_run[k]["ymin"] for k in labels])
        out["spread_mean"] = _std([per_run[k]["ymean"] for k in labels])
        allv = [v for k in labels for v in res[k][0] if v == v]
        out["range"] = (max(allv) - min(allv)) if allv else 0.0
    else:
        lengths = {}
        for k in labels:
            pts = [tuple(res[k][d][i] for d in range(dims)) for i in range(len(grid)) if all(res[k][d][i] == res[k][d][i] for d in range(dims))]
            lengths[k] = sum(math.dist(pts[i], pts[i - 1]) for i in range(1, len(pts)))
        out["lengths"] = lengths; out["spread_length"] = _std(list(lengths.values()))
        allv = [res[k][d][i] for k in labels for d in range(dims) for i in range(len(grid)) if res[k][d][i] == res[k][d][i]]
        out["range"] = (max(allv) - min(allv)) if allv else 0.0
    return out


ALIGN_FIRST_MOVE = "first move"
ALIGN_TEST_START = "test start"


def align_offset(run: Run, align: str) -> float:
    """Seconds into the run's files at which its time base is zeroed: 0 for the test's start; for ALIGN_FIRST_MOVE the start of the
    run's first move / coupled move step (from the report), so runs whose homing took a different time still line up on the motion
    under test (0.8.98). A report without a move step aligns at the test's start."""
    if align != ALIGN_FIRST_MOVE:
        return 0.0
    for st in run.report.get("steps") or []:
        lab = str(st.get("label", ""))
        if (lab.startswith("move") or lab.startswith("coupled move")) and isinstance(st.get("t_start_s"), (int, float)):
            return float(st["t_start_s"])
    return 0.0


def _name(kind: str, base: str, ent: Optional[Dict]) -> str:
    """How a source is shown: a labeled IMU by its short name - "imu: Livox Mid-360 IMU 47MCP..." , "sine_move: VectorNav VN-100
    100426" - and anything else by its file's name."""
    if not ent:
        return base
    short = str(ent.get("short") or ent.get("label") or ent.get("key") or "")
    return "%s: %s" % (base, short) if short else base


def compare_pair(per_run: Dict[str, Tuple[Tuple, Tuple]], name_a: str, name_b: str) -> Optional[Dict]:
    """Two IMUs' readings of one signal, run by run: per_run {run label: ((tA, yA), (tB, yB))}. The figure is the DIFFERENCE A - B on
    the time both have: its RMS and its largest size pooled over the runs, its mean (the offset between the two), and the spread of
    each run's largest difference. Shaped as compare_curves' result, with the latest run's two curves for the plot. None when no run
    has both."""
    last = None; stats = {}; pooled = []; signed = []
    for label, ((ta, ya), (tb, yb)) in per_run.items():
        cc = compare_curves({name_a: (ta, [ya]), name_b: (tb, [yb])}, dims=1)
        if not cc:
            continue
        a, b = cc["curves"][name_a][0], cc["curves"][name_b][0]
        d = [(x - y) for x, y in zip(a, b) if x == x and y == y]
        if not d:
            continue
        ad = [abs(v) for v in d]
        at = [cc["grid"][i] for i, (x, y) in enumerate(zip(a, b)) if x == x and y == y][ad.index(max(ad))]
        stats[label] = {"rms": math.sqrt(sum(v * v for v in d) / len(d)), "max": max(ad), "max_at": at, "mean": sum(d) / len(d)}
        pooled.extend(ad); signed.extend(d); last = cc
    if last is None:
        return None
    worst = max(stats, key=lambda k: stats[k]["max"])
    out = dict(last)
    out.update({"per_run": stats, "rms": math.sqrt(sum(v * v for v in pooled) / len(pooled)), "max": stats[worst]["max"], "worst": worst, "runs": len(stats),
                "bias": sum(signed) / len(signed), "spread_max": _std([v["max"] for v in stats.values()]), "spread_min": float("nan"), "spread_mean": _std([v["mean"] for v in stats.values()])})
    return out


def analyze(runs: Sequence[Run], progress=None, align: str = ALIGN_FIRST_MOVE) -> Dict:
    """The repeatability of every track and every monitor signal over the runs: {"runs": [...], "items": [...]} with one item per
    (kind, source, signal): kind "track", "monitor" or "compare"; source the track's label or the monitor's name (a motor id, "imu");
    signal "xyz" for a track; unit; and compare_curves' figures. progress(text) is told what is being read. align: where the monitor
    signals' time base is zeroed (ALIGN_FIRST_MOVE, ALIGN_TEST_START); a track is always aligned at its own first point.
    0.8.104: a run may hold several IMUs. Each IMU's files are compared with the SAME IMU's files of the other runs (by the key the
    report gives, so the test's IMU changing from one run to the next does not mix them), every source carries the IMU's name, and
    the "compare" items put two IMUs of the same run side by side (compare_pair over COMPARE_SIGNALS)."""
    items = []
    labels = {r: r.label for r in runs}
    offsets = {r: align_offset(r, align) for r in runs}
    # the tracks: one group per (label, IMU)
    groups: Dict[Tuple[str, str], Dict] = {}
    for r in runs:
        for name, p in r.tracks.items():
            base, ent = r.imu_of_track(name)
            g = groups.setdefault((base, str((ent or {}).get("key", ""))), {"name": _name("track", base, ent), "files": {}})
            g["name"] = _name("track", base, ent); g["files"][r] = p
    for gk in sorted(groups):
        curves = {}
        for r, p in groups[gk]["files"].items():
            if progress:
                progress("reading %s" % os.path.basename(p))
            try:
                t, pts = load_track(p)
            except Exception:
                continue
            if len(t) >= 2:
                curves[labels[r]] = (t, [[q[0] for q in pts], [q[1] for q in pts], [q[2] for q in pts]])
        res = compare_curves(curves, dims=3)
        if res:
            res.update({"kind": "track", "source": groups[gk]["name"], "signal": "xyz", "unit": "mm", "present": len(curves)})
            items.append(res)
    # the monitors: a motor's by its name, an IMU's by the IMU
    mgroups: Dict[Tuple[int, str], Dict] = {}
    for r in runs:
        for name, p in r.monitors.items():
            imu = r.is_imu(name); ent = r.imu_of_monitor(name) if imu else None
            key = (1, "imu:" + str(ent.get("key", name))) if ent else (1 if imu else 0, name)
            g = mgroups.setdefault(key, {"name": _name("monitor", "imu", ent) if ent else name, "imu": imu, "ent": ent, "files": {}})
            g["files"][r] = p
            if ent:
                g["name"] = _name("monitor", "imu", ent); g["ent"] = ent
    imu_data = {}                                                                  # group key -> {run: (t, cols)}, for the comparison of IMUs
    for gk in sorted(mgroups):
        g = mgroups[gk]; name = g["name"]
        wanted = IMU_SIGNALS if g["imu"] else MOTOR_SIGNALS
        data = {}; by_run = {}
        for r, p in g["files"].items():
            if progress:
                progress("reading %s" % os.path.basename(p))
            try:
                t, cols = load_monitor(p, wanted, zero=not g["imu"])
            except Exception:
                continue
            off = offsets[r]
            if off:
                keep = [i for i, tt in enumerate(t) if tt >= off]                      # the run's time base zeroed at its first move
                t = [t[i] - off for i in keep]; cols = {k: [v[i] for i in keep] for k, v in cols.items()}
            data[labels[r]] = (t, cols); by_run[r] = (t, cols)
        if g["imu"] and g["ent"]:
            imu_data[gk] = by_run
        signals = sorted({s for _, cols in data.values() for s in cols}, key=lambda s: (wanted.index(s) if s in wanted else 999, s))
        for dup, keep in (("actuator__position__fxp_rad", "actuator__position__rad__fxp"), ("actuator__velocity__fxp_radps", "actuator__velocity__radps__fxp"),
                          ("actuator__effort__fxp_nm", "actuator__effort__nm__fxp"), ("actuator__position__fxp_rad", "actuator__position__m__fxp"),
                          ("actuator__velocity__fxp_radps", "actuator__velocity__mps__fxp"), ("actuator__effort__fxp_nm", "actuator__effort__n__fxp")):
            if dup in signals and keep in signals:
                signals.remove(dup)                                                  # the same quantity under its generic name
        for sig in signals:
            curves = {k: (t, [cols[sig]]) for k, (t, cols) in data.items() if sig in cols and len(t) >= 2}
            res = compare_curves(curves, dims=1)
            if not res:
                continue
            if res["range"] < 1e-9 or all(abs(v) < 1e-12 for k in res["curves"] for v in res["curves"][k][0] if v == v):
                continue                                                         # a signal that never moves says nothing about repeatability
            res.update({"kind": "monitor", "source": name, "signal": sig, "unit": unit_of(sig), "present": len(curves)})
            items.append(res)
    # the IMUs of a run against each other: the test's IMU (of the newest run that has one) against every other
    def series(cols, sig):
        if sig == "rate_mag":
            if not all(k in cols for k in ("rate_x", "rate_y", "rate_z")):
                return None
            return [math.sqrt(x * x + y * y + z * z) if x == x and y == y and z == z else float("nan") for x, y, z in zip(cols["rate_x"], cols["rate_y"], cols["rate_z"])]
        return cols.get(sig)
    keys = sorted(imu_data)
    prim = next((k for r in reversed(list(runs)) for k in keys if r in imu_data[k] and (r.imu_of_monitor("imu") or {}).get("key") == mgroups[k]["ent"].get("key")), keys[0] if keys else None)
    for kb in keys:
        if prim is None or kb == prim:
            continue
        na = str(mgroups[prim]["ent"].get("short") or "IMU A"); nb = str(mgroups[kb]["ent"].get("short") or "IMU B")
        for sig in COMPARE_SIGNALS:
            per_run = {}
            for r in runs:
                if r in imu_data[prim] and r in imu_data[kb]:
                    (ta, ca), (tb, cb) = imu_data[prim][r], imu_data[kb][r]
                    ya, yb = series(ca, sig), series(cb, sig)
                    if ya and yb and len(ta) >= 2 and len(tb) >= 2 and any(v == v for v in ya) and any(v == v for v in yb):
                        per_run[labels[r]] = ((ta, ya), (tb, yb))
            res = compare_pair(per_run, na, nb)
            if res:
                res.update({"kind": "compare", "source": "%s vs %s" % (na, nb), "signal": sig, "unit": unit_of(sig), "present": len(per_run)})
                items.append(res)
    return {"runs": list(runs), "items": items}


def table_rows(result: Dict) -> List[Dict]:
    """One row per item for a table or a CSV: kind, source, signal, unit, runs, rms, max, worst, spread_max, spread_min, range."""
    rows = []
    for it in result.get("items", []):
        rows.append({"kind": it["kind"], "source": it["source"], "signal": it["signal"], "unit": it.get("unit", ""), "runs": it["runs"],
                     "rms": it["rms"], "max": it["max"], "max_at_s": it["per_run"][it["worst"]]["max_at"], "worst": it["worst"],
                     "spread_max": it.get("spread_max", it.get("spread_length", float("nan"))), "spread_min": it.get("spread_min", float("nan")),
                     "range": it.get("range", float("nan")), "t_common_s": it["t_common"], "bias": it.get("bias", float("nan"))})
    return rows


def write_csv(path: str, result: Dict) -> int:
    """The table to a CSV beside the run's report; returns the rows written."""
    rows = table_rows(result)
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["# AxonDrive repeatability: %d run(s) of %s" % (len(result.get("runs", [])), (result["runs"][0].test_id if result.get("runs") else ""))])
        w.writerow(["# runs: " + "; ".join(r.label for r in result.get("runs", []))])
        w.writerow(["kind", "source", "signal", "unit", "runs", "rms_dev", "max_dev", "max_dev_at_s", "worst_run", "spread_of_max", "spread_of_min", "range", "t_common_s", "mean_diff"])
        for r in rows:
            w.writerow([r["kind"], r["source"], r["signal"], r["unit"], r["runs"], "%.6g" % r["rms"], "%.6g" % r["max"], "%.3f" % r["max_at_s"], r["worst"],
                        "%.6g" % r["spread_max"], "%.6g" % r["spread_min"], "%.6g" % r["range"], "%.2f" % r["t_common_s"],
                        ("%.6g" % r["bias"]) if r["bias"] == r["bias"] else ""])
    return len(rows)
