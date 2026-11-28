"""repeatability (0.8.98): the last n runs of a test compared track by track and signal by signal."""
import json
import math
import os

from src import repeatability as RP
from src import trackfile as TF


def _run_folder(root, stamp, serial, no, test_id, track_shift=(0.0, 0.0, 0.0), sig_shift=0.0, started="2026-11-27 10:00:00", t_end=10.0):
    base = "%s_%s" % (stamp, serial); folder = os.path.join(root, "%s_%03d" % (base, no)); os.makedirs(folder)
    with open(os.path.join(folder, "%s_report_%03d.json" % (base, no)), "w") as fh:
        json.dump({"test_id": test_id, "outcome": "PASS", "started": started, "dut": {"serial": serial}}, fh)
    rows = [(1000.0 + i * 0.1, 0.1 * math.sin(i * 0.1) + track_shift[0] / 1000.0, 1.2 + track_shift[1] / 1000.0, -0.15 + 0.05 * math.cos(i * 0.1) + track_shift[2] / 1000.0, 0.0, 0.0, 0.0)
            for i in range(int(t_end * 10) + 1)]
    TF.save(os.path.join(folder, "%s_sine_move_track_%03d.csv" % (base, no)), "csv", rows, [], (0.0, 0.0, 0.0), {"system": "s", "mode": "arm"})
    with open(os.path.join(folder, "%s_ML_001_monitor_%03d.csv" % (base, no)), "w") as fh:
        fh.write("t_s,actuator__position__m__fxp,actuator__effort__n__fxp,flag\n")
        for i in range(int(t_end * 100) + 1):
            t = i / 100.0
            fh.write("%.4f,%.6f,%.3f,0\n" % (t + 5.0, 0.01 * math.sin(t) + sig_shift, 100.0 * math.cos(t), ))
    return folder


def test_find_runs_and_the_metric(tmp_path):
    root = str(tmp_path)
    f1 = _run_folder(root, "20261127_100000", "SN1", 1, "t_X", started="2026-11-27 10:00:00")
    f2 = _run_folder(root, "20261127_101000", "SN1", 2, "t_X", started="2026-11-27 10:10:00")
    f3 = _run_folder(root, "20261127_102000", "SN1", 3, "t_X", track_shift=(3.0, 0.0, 4.0), sig_shift=0.002, started="2026-11-27 10:20:00")
    _run_folder(root, "20261127_103000", "SN9", 4, "t_OTHER", started="2026-11-27 10:30:00")
    f5 = _run_folder(root, "20261127_104000", "SN1", 5, "t_X", started="2026-11-27 10:40:00")
    runs = RP.find_runs(root, "t_X", n=5)
    assert [r.run_no for r in runs] == [1, 2, 3, 5] and runs[0].serial == "SN1" and runs[0].tracks == {"sine_move": os.path.join(f1, "20261127_100000_SN1_sine_move_track_001.csv")}
    assert set(runs[0].monitors) == {"ML_001"} and runs[-1].label.startswith("run 005")
    assert [r.run_no for r in RP.find_runs(root, "t_X", n=2)] == [3, 5]                                  # the last two
    assert [r.run_no for r in RP.find_runs(root, "t_X", up_to=os.path.join(f3, "x_report_003.json"), n=5)] == [1, 2, 3]   # up to the one shown
    assert RP.find_runs(root, "t_NONE") == [] and RP.unit_of("actuator__position__m__fxp") == "m" and RP.unit_of("att_pitch") == "deg" and RP.unit_of("actuator__effort__fxp_nm") == "N m"
    # two identical runs: no deviation at all
    res = RP.analyze(RP.find_runs(root, "t_X", up_to=f2, n=2))
    kinds = {(i["kind"], i["source"], i["signal"]): i for i in res["items"]}
    assert ("track", "sine_move", "xyz") in kinds and ("monitor", "ML_001", "actuator__position__m__fxp") in kinds and ("monitor", "ML_001", "flag") not in kinds   # a flat signal is left out
    assert kinds[("track", "sine_move", "xyz")]["rms"] < 1e-9 and kinds[("monitor", "ML_001", "actuator__effort__n__fxp")]["max"] < 1e-9
    # three runs, one shifted: the shifted run is the worst; the track's distance is the 3-D shift x 2/3 (the mean moved a third of the way)
    res = RP.analyze(RP.find_runs(root, "t_X", up_to=f3, n=3))
    tr = next(i for i in res["items"] if i["kind"] == "track")
    assert tr["runs"] == 3 and tr["worst"].startswith("run 003") and abs(tr["max"] - 5.0 * 2 / 3) < 0.05 and abs(tr["rms"] - math.sqrt((2 * (5 / 3) ** 2 + (10 / 3) ** 2) / 3)) < 0.05
    pos = next(i for i in res["items"] if i["signal"] == "actuator__position__m__fxp")
    assert pos["worst"].startswith("run 003") and abs(pos["max"] - 0.002 * 2 / 3) < 1e-6 and abs(pos["spread_max"] - 0.002 / math.sqrt(3)) < 1e-6 and pos["unit"] == "m"
    assert abs(pos["t_common"] - 10.0) < 0.02 and len(pos["grid"]) == int(pos["t_common"] * RP.RESAMPLE_HZ) + 1
    rows = RP.table_rows(res); assert len(rows) == len(res["items"]) and rows[0]["kind"] == "track"
    out = os.path.join(root, "rep.csv"); assert RP.write_csv(out, res) == len(rows)
    lines = open(out).read().splitlines(); assert lines[0].startswith("# AxonDrive repeatability: 3 run(s) of t_X") and lines[2].startswith("kind,source,signal") and len(lines) == 3 + len(rows)
    # the resampler
    assert RP.resample([0.0, 1.0, 2.0], [0.0, 10.0, 20.0], [0.5, 1.5, 2.5]) == [5.0, 15.0] + [float("nan")] or math.isnan(RP.resample([0.0, 1.0, 2.0], [0.0, 10.0, 20.0], [0.5, 1.5, 2.5])[2])


def test_signals_align_at_the_first_move(tmp_path):
    """A run whose homing took longer has its move later in the file: aligned at the first move, the runs agree; at the test's
    start, they differ by the shift."""
    root = str(tmp_path)
    f1 = _run_folder(root, "20261127_110000", "SN2", 1, "t_A", started="2026-11-27 11:00:00")
    f2 = _run_folder(root, "20261127_111000", "SN2", 2, "t_A", started="2026-11-27 11:10:00")
    # run 2's move step starts 1 s later: its report says so, and its monitor file is the same signal shifted by 1 s
    for f, move_t in ((f1, 3.0), (f2, 4.0)):
        rp = [p for p in os.listdir(f) if p.endswith(".json")][0]
        with open(os.path.join(f, rp)) as fh:
            rep = json.load(fh)
        rep["steps"] = [{"label": "enable (node 1)", "t_start_s": 0.0}, {"label": "move mX (node 1)", "t_start_s": move_t}]
        with open(os.path.join(f, rp), "w") as fh:
            json.dump(rep, fh)
    mon = [p for p in os.listdir(f2) if p.endswith("_monitor_002.csv")][0]
    with open(os.path.join(f2, mon), "w") as fh:
        fh.write("t_s,actuator__position__m__fxp,actuator__effort__n__fxp,flag\n")
        for i in range(1101):
            t = i / 100.0
            fh.write("%.4f,%.6f,%.3f,0\n" % (t + 5.0, 0.01 * math.sin(t - 1.0) if t >= 1.0 else 0.01 * math.sin(-1.0), 100.0 * math.cos(t - 1.0) if t >= 1.0 else 100.0 * math.cos(-1.0)))
    runs = RP.find_runs(root, "t_A", n=2)
    assert RP.align_offset(runs[0], RP.ALIGN_FIRST_MOVE) == 3.0 and RP.align_offset(runs[1], RP.ALIGN_FIRST_MOVE) == 4.0 and RP.align_offset(runs[1], RP.ALIGN_TEST_START) == 0.0
    aligned = RP.analyze(runs, align=RP.ALIGN_FIRST_MOVE); plain = RP.analyze(runs, align=RP.ALIGN_TEST_START)
    pa = next(i for i in aligned["items"] if i["signal"] == "actuator__position__m__fxp"); pp = next(i for i in plain["items"] if i["signal"] == "actuator__position__m__fxp")
    assert pa["max"] < 1e-4 and pp["max"] > 0.004, (pa["max"], pp["max"])
    assert RP.find_runs(root, "t_A", n=2)[0].run_no == 1
    os.rename(f2, f2 + "_FAILED")                                                                   # 0.8.98: the folder's outcome suffix is read past
    r2 = RP.find_runs(root, "t_A", n=2)[1]; assert r2.run_no == 2 and r2.folder.endswith("_FAILED") and "ML_001" in r2.monitors and "sine_move" in r2.tracks
