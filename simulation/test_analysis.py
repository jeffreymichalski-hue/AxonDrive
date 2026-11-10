"""The signal catalog, the session recorder and the analysis (no Tk)."""
import json, math, os, sys, tempfile, threading, time, types
from collections import deque
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from src import signals as SIG, analysis as AN, fleetlink as FL


def test_catalog_groups_and_drive_kinds():
    names = ["actuator__position__fxp_rad", "actuator__velocity__fxp_radps", "actuator__effort__fxp_nm", "motor__effort__a__fxp", "vbus_current__a__fxp",
             "motor__voltage__fxp_v", "driver_fet_temp_A_c", "cmd:cmd__actuator__position__rad", "cmd:gain__actuator_impedance_kp__fxp_nmprad", "cmd:control_mode",
             "status_word", "diag__faults_0__x", "A1339_angle", "A1339_field_strength_mT", "ecat_miss_count", "slow:bus_voltage__fxp_v", "something_new"]
    c = SIG.catalog(names, "rotary")
    assert list(c) == ["Physical", "Mechanical", "Electrical", "Temperature", "Command", "Encoders / Feedback", "Status"]
    assert [d["label"] for d in c["Physical"]["Position"]] == ["Output position"] and c["Physical"]["Position"][0]["unit"] == "rad"
    assert [d["label"] for d in c["Mechanical"]["Effort"]] == ["Output effort"]
    assert [d["label"] for d in c["Electrical"]["Currents"]] == ["Bus current", "Motor current (q)"] and [d["label"] for d in c["Electrical"]["Voltages"]] == ["Bus voltage (slow)", "Motor voltage"]
    assert [d["label"] for d in c["Temperature"]["Drive"]] == ["FET A temperature"]
    assert [d["label"] for d in c["Command"]["Position"]] == ["Commanded position"] and c["Command"]["Gains"][0]["label"] == "Stiffness Kp" and c["Command"]["Mode"][0]["label"] == "Control mode"
    assert [d["label"] for d in c["Encoders / Feedback"]["Absolute encoder"]] == ["Encoder angle (A1339)", "Encoder field strength"]
    assert "Something new" in [d["label"] for d in c["Status"]["Other"]] and "Status word" in [d["label"] for d in c["Status"]["Status words"]]
    lin = SIG.catalog(names, "linear")
    assert "Encoders / Feedback" not in lin                                                                      # rotary-only signals are left out
    assert lin["Physical"]["Position"][0]["unit"] == "m" and lin["Mechanical"]["Effort"][0]["unit"] == "N" and lin["Command"]["Gains"][0]["unit"] == "N/m"
    assert [d["label"] for g in SIG.catalog(names, "rotary", "current").values() for v in g.values() for d in v] == ["Bus current", "Motor current (q)"]
    assert SIG.preset("Faults", names) == ["diag__faults_0__x", "status_word", "ecat_miss_count"]
    ex = SIG.export_rules(); assert ex["categories"][0] == "Physical" and len(ex["rules"]) == len(SIG._RULES) and ex["rules"][0]["pattern"].startswith("^cmd__actuator__position")


class M:
    def __init__(self, label, n=400 * 3):
        self.lock = threading.RLock(); self.label = label; self.node = 1; self.motor_type = "rotary"
        self.hist_t = deque(maxlen=400 * 120); self.hist = {"actuator__position__fxp_rad": deque(maxlen=400 * 120), "cmd:cmd__actuator__position__rad": deque(maxlen=400 * 120)}
        self.t = 0.0
        self.feed(n)
    def feed(self, n):
        with self.lock:
            for _ in range(n):
                self.t += 0.0025; self.hist_t.append(self.t)
                self.hist["cmd:cmd__actuator__position__rad"].append(math.sin(self.t)); self.hist["actuator__position__fxp_rad"].append(math.sin(self.t) + 0.01)


def test_recorder_captures_the_whole_test_and_analysis_finds_the_tracking_error():
    tmp = tempfile.mkdtemp(); stem = os.path.join(tmp, "reports", "20261109-t_R001-x")
    m = M("ML_001")
    rec = FL.SessionRecorder([m], stem); rec.start()
    for _ in range(3):
        time.sleep(0.4); m.feed(400)                                    # the test runs on: 1 s more each time
    files = rec.stop()
    f = files["ML_001"]; assert f["path"].endswith("_monitor_ML_001.csv") and f["rows"] == 1200 and f["drive"] == "rotary"      # only what happened during the test
    t, cols = AN.read_csv(f["path"]); assert len(t) == 1200 and abs(t[-1] - 2.9975) < 1e-6 and set(cols) == set(m.hist)
    a = AN.analyze(t, cols, "rotary")
    tr = a["tracking"]["actuator__position__fxp_rad"]
    assert abs(tr["max_abs"] - 0.01) < 1e-6 and abs(tr["rms"] - 0.01) < 1e-6 and tr["label"] == "Output position tracking error" and tr["unit"] == "rad"
    s = a["signals"]["actuator__position__fxp_rad"]; assert s["label"] == "Output position" and s["max"] <= 1.01 and s["n"] == 1200 and a["rate_hz"] == 400.0
    assert "tracking error: max 0.01 rad" in "; ".join(AN.summary_lines(a))
    t2, c2 = AN.read_csv(f["path"], every=8); assert len(t2) == 150
    ana = FL.analyze_session(files); assert ana["ML_001"]["samples"] == 1200
    a2 = AN.analyze([], {}, "rotary"); assert a2["samples"] == 0 and a2["signals"] == {}


def test_recorder_drain_is_cheap_with_a_full_history():
    import time
    from collections import deque
    N = 400 * 120
    m = M("ML_001", n=0)
    m.hist_t = deque((i * 0.0025 for i in range(N)), maxlen=N)
    m.hist = {"s%d" % k: deque((float(i) for i in range(N)), maxlen=N) for k in range(40)}
    rec = FL.SessionRecorder([m], os.path.join(tempfile.mkdtemp(), "x")); rec.start()
    with m.lock:
        for i in range(400):
            m.hist_t.append(120 + i * 0.0025)
            for k in m.hist:
                m.hist[k].append(1.0)
    t = time.time(); rec._drain(); dt = time.time() - t
    files = rec.stop()
    assert files["ML_001"]["rows"] == 400 and dt < 0.2, dt                 # one second of new samples, not the whole 120 s ring (that froze the application)


if __name__ == "__main__":
    for n, f in sorted(globals().items()):
        if n.startswith("test_") and callable(f):
            f(); print("ok", n)
