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
    assert list(c) == ["Motion", "Electrical", "Control", "Status"]
    assert [d["label"] for d in c["Motion"]["Position"]] == ["Output position"] and c["Motion"]["Position"][0]["unit"] == "rad"
    assert [d["label"] for d in c["Electrical"]["Currents"]] == ["Bus current", "Motor current (q)"]
    assert [d["label"] for d in c["Electrical"]["Voltages"]] == ["Bus voltage (slow)", "Motor voltage"]
    assert [d["label"] for d in c["Control"]["Commands"]] == ["Commanded position"] and c["Control"]["Gains"][0]["label"] == "Stiffness Kp" and c["Control"]["Gains"][0]["unit"] == "N m/rad"
    assert "Encoder angle (A1339)" in [d["label"] for d in c["Status"]["Sensors"]] and "Something new" in [d["label"] for d in c["Status"]["Other"]]
    lin = SIG.catalog(names, "linear")
    assert "Sensors" not in lin["Status"] or all("A1339" not in d["label"] for d in lin["Status"]["Sensors"])      # rotary-only signals are left out
    assert lin["Motion"]["Position"][0]["unit"] == "m" and lin["Motion"]["Effort"][0]["unit"] == "N" and lin["Control"]["Gains"][0]["unit"] == "N/m"
    assert [d["label"] for g in SIG.catalog(names, "rotary", "current").values() for v in g.values() for d in v] == ["Bus current", "Motor current (q)"]
    assert SIG.preset("Faults", names) == ["diag__faults_0__x", "ecat_miss_count"]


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


if __name__ == "__main__":
    for n, f in sorted(globals().items()):
        if n.startswith("test_") and callable(f):
            f(); print("ok", n)
