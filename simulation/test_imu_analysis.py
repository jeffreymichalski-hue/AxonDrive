"""imu_analysis: the metrics of a recording, the step response, the criteria; and the engine judging a test's criteria at its end."""
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import imu_analysis as IA, imu_track as IT, sensors as S    # noqa: E402
from src.testplan import TestEngine, Test, Step                      # noqa: E402

G = S.G


def test_the_catalog_names_every_metric_with_a_unit():
    names = [k for k, _, _ in IA.CATALOG]
    assert len(names) == len(set(names)) and "imu.gl.vec.max" in names and "step.overshoot_pct.max" in names and "imu.att.pitch.range" in names
    assert IA.UNITS["imu.gl.vec.max"] == "g" and IA.UNITS["step.settle_s.mean"] == "s" and IA.UNITS["imu.rate.vec.max"] == "deg/s"
    assert "gravity removed" in IA.LABELS["imu.gl.x.min"] and "over the step moves" in IA.LABELS["step.rise_s.max"]


def test_imu_metrics_from_a_recording():
    t = [i * 0.01 for i in range(300)]
    cols = {"g_x": [0.0] * 300, "g_y": [0.0] * 300, "g_z": [1.0 + (0.5 if 100 <= i < 200 else 0.0) for i in range(300)],
            "g_vec": [1.0 + (0.5 if 100 <= i < 200 else 0.0) for i in range(300)],
            "gl_x": [0.2 * math.sin(i * 0.1) for i in range(300)], "gl_y": [0.0] * 300, "gl_z": [0.0] * 300, "gl_vec": [abs(0.2 * math.sin(i * 0.1)) for i in range(300)],
            "att_pitch": [10.0 if i >= 150 else 0.0 for i in range(300)], "att_roll": [0.0] * 300, "att_yaw": [float("nan")] * 300,
            "rate_x": [0.0] * 300, "rate_y": [30.0 if 148 <= i < 152 else 0.0 for i in range(300)], "rate_z": [0.0] * 300}
    m = IA.imu_metrics(t, cols)
    assert m["imu.g.z.max"] == 1.5 and m["imu.g.z.min"] == 1.0 and abs(m["imu.g.z.mean"] - 1.1667) < 1e-3 and m["imu.g.vec.range"] == 0.5
    assert abs(m["imu.gl.vec.max"] - 0.2) < 1e-3 and m["imu.gl.y.max"] == 0.0 and "imu.gl.x.range" not in m
    assert m["imu.att.pitch.max"] == 10.0 and m["imu.att.pitch.range"] == 10.0 and "imu.att.yaw.max" not in m                  # all-NaN: no metric
    assert m["imu.rate.y.max"] == 30.0 and m["imu.rate.vec.max"] == 30.0 and m["imu.samples"] == 300 and abs(m["imu.span_s"] - 2.99) < 1e-9
    m2 = IA.imu_metrics(t, cols, t_from=2.0)                                                                                   # a window: after the step only
    assert m2["imu.g.z.max"] == 1.0 and m2["imu.att.pitch.min"] == 10.0 and m2["imu.samples"] == 100
    assert IA.imu_metrics([], {}) == {} and IA.imu_metrics(t, cols, t_from=99.0) == {}


def _second_order(t, t_step, A, wn=12.0, zeta=0.4):
    """An underdamped second-order step response: the IMU's attitude after a step of A degrees commanded at t_step."""
    out = []
    for ti in t:
        if ti < t_step:
            out.append(0.0); continue
        tau = ti - t_step; wd = wn * math.sqrt(1 - zeta * zeta)
        out.append(A * (1 - math.exp(-zeta * wn * tau) * (math.cos(wd * tau) + zeta / math.sqrt(1 - zeta * zeta) * math.sin(wd * tau))))
    return out


def test_the_step_response_figures():
    t = [i * 0.002 for i in range(2000)]                                       # 4 s at 500 Hz
    y = _second_order(t, 0.5, 10.0)
    r = IA.step_response(t, y, 0.5)
    assert abs(r["final_deg"] - 10.0) < 0.02 and abs(r["change_deg"] - 10.0) < 0.02
    assert abs(r["overshoot_pct"] - 25.4) < 1.5                                 # zeta 0.4: exp(-pi zeta / sqrt(1 - zeta^2)) = 25.4 %
    assert abs(r["peak_s"] - math.pi / (12.0 * math.sqrt(1 - 0.16))) < 0.01     # pi / wd
    assert 0.05 < r["rise_s"] < 0.2 and 0.5 < r["settle_s"] < 1.2 and r["peak_deg"] > 12.0 and r["sse_deg"] < 0.05
    # a negative step, and a critically damped one with no overshoot
    r2 = IA.step_response(t, [-v for v in y], 0.5); assert abs(r2["change_deg"] + 10.0) < 0.02 and abs(r2["overshoot_pct"] - r["overshoot_pct"]) < 0.01 and r2["peak_deg"] < -12.0
    y3 = _second_order(t, 0.5, 10.0, zeta=0.99); r3 = IA.step_response(t, y3, 0.5); assert r3["overshoot_pct"] < 0.5 and r3["settle_s"] < r["settle_s"] + 0.5
    assert IA.step_response(t[:4], y[:4], 0.5) == {} and IA.step_response(t, [0.0] * 2000, 0.5)["overshoot_pct"] == 0.0
    # over repeats: max / min / mean
    m = IA.step_metrics([r, r3])
    assert m["step.overshoot_pct.max"] == r["overshoot_pct"] and m["step.overshoot_pct.min"] == r3["overshoot_pct"] and m["step.count"] == 2
    assert abs(m["step.final_deg.mean"] - (r["final_deg"] + r3["final_deg"]) / 2) < 1e-9
    cols = {"att_pitch": y, "att_roll": [0.0] * 2000, "att_yaw": [1.0] * 2000}
    assert IA.pick_attitude_channel(cols, range(2000)) == "att_pitch"


def test_the_criteria_are_judged_on_the_metrics():
    m = {"imu.gl.vec.max": 1.23, "step.overshoot_pct.max": 12.0}
    rows = IA.evaluate([{"metric": "imu.gl.vec.max", "min": 1.0}, {"metric": "imu.gl.vec.max", "min": 1.5}, {"metric": "step.overshoot_pct.max", "max": 10.0},
                        {"metric": "step.settle_s.max", "max": 1.0}, {"metric": "imu.gl.vec.max", "min": 1.0, "max": 1.3}], m)
    assert [r["ok"] for r in rows] == [True, False, False, False, True]
    assert rows[0]["text"] == "imu.gl.vec.max = 1.23 g (min 1)" and "not measured" in rows[3]["text"] and "(min 1 max 1.3)" in rows[4]["text"]
    assert IA.evaluate([], m) == [] and IA.evaluate(None, m) == []
    lines = IA.g_table_lines({"imu.g.z.max": 1.5, "imu.g.z.min": 1.0, "imu.g.z.mean": 1.2, "imu.gl.vec.max": 0.2})
    assert lines[0].startswith("G force, gravity included") and any(l.strip().startswith("Z") and "1.500" in l for l in lines) and any("Vector" in l and "0.200" in l for l in lines)


def test_the_engine_judges_the_criteria_at_the_end():
    """The criteria become result rows after the steps; a failing one fails the test; without an analysis every criterion fails as
    'not measured'; an aborted run is not judged."""
    def run(eng, t):
        assert eng.start(t, {}); t0 = time.time()
        while eng.running and time.time() - t0 < 10:
            time.sleep(0.05)
    class Mo:
        def connect(self): return True, ""
    t = Test("t905", "criteria", steps=[Step("connect", 1)], criteria=[{"metric": "imu.gl.vec.max", "min": 1.0}, {"metric": "imu.att.pitch.range", "max": 20.0}])
    eng = TestEngine(lambda: None, Mo(), lambda s: None, metrics=lambda e: {"imu.gl.vec.max": 1.4, "imu.att.pitch.range": 12.0})
    run(eng, t)
    assert eng.outcome == "PASS" and len(eng.results) == 3 and eng.results[1].status == "pass" and eng.results[1].label.startswith("criterion: G force vec")
    assert eng.results[2].detail == "imu.att.pitch.range = 12 deg (max 20)" and eng.metrics["imu.gl.vec.max"] == 1.4 and len(eng.criteria_results) == 2
    eng = TestEngine(lambda: None, Mo(), lambda s: None, metrics=lambda e: {"imu.gl.vec.max": 0.6, "imu.att.pitch.range": 12.0})
    run(eng, t); assert eng.outcome == "FAIL" and eng.results[1].status == "fail" and eng.results[2].status == "pass"
    eng = TestEngine(lambda: None, Mo(), lambda s: None)                                     # no analysis: not measured
    run(eng, t); assert eng.outcome == "FAIL" and all(r.status == "fail" and "not measured" in r.detail for r in eng.results[1:])
    import json
    d = json.load(open(eng.result_path)); assert len(d["criteria"]) == 2 and d["criteria"][0]["ok"] is False and d["metrics"] == {}
    t2 = Test("t906", "no criteria", steps=[Step("connect", 1)])
    eng = TestEngine(lambda: None, Mo(), lambda s: None, metrics=lambda e: {"imu.gl.vec.max": 0.6})
    run(eng, t2); assert eng.outcome == "PASS" and len(eng.results) == 1 and eng.metrics == {}       # no criteria: no analysis asked for
    # the file round trip and the validation
    t.save(); back = Test.load(t.path()); assert back.criteria == t.criteria
    bad = Test("t907", "bad", steps=[Step("connect", 1)], criteria=[{"metric": "nothing.here", "min": 1}, {"metric": "imu.g.x.max"}])
    errs = bad.validate({}); assert len(errs) == 2 and "unknown metric" in errs[0] and "needs a min or a max" in errs[1]
    for p in (t.path(),):
        try:
            os.remove(p)
        except OSError:
            pass
