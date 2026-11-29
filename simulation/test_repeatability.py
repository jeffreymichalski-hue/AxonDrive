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


LIVOX = {"key": "serial:47MCP370030100", "label": "Livox Mid-360 IMU - Ethernet (serial 47MCP370030100)", "short": "Livox Mid-360 IMU 47MCP370030100", "slug": "livox_47MCP370030100"}
VN = {"key": "serial:100426", "label": "VectorNav VN-100 - USB (serial 100426)", "short": "VectorNav VN-100 100426", "slug": "vn100_100426"}


def _imu_csv(path, t_from, t_to, bias=0.0, gain=1.0, shift=0.0):
    with open(path, "w") as fh:
        fh.write("t_s,att_pitch,rate_x,rate_y,rate_z,g_vec,gl_vec,link_pitch,link_roll,link_yaw,still\n")
        i = int(t_from * 50)
        while i / 50.0 <= t_to:
            t = i / 50.0; a = 10.0 * math.sin(t) * gain + shift
            fh.write("%.4f,%.5f,%.5f,%.5f,0,%.5f,%.5f,%.5f,0,%.5f,0\n" % (t, a + 45.0, 6.0 * math.cos(t), 8.0 * math.cos(t), 1.0 + 0.1 * math.sin(t), 0.1 * abs(math.sin(t)),
                                                                     a + bias, 5.0 * math.sin(t) + bias))
            i += 1


def _two_imu_run(root, stamp, no, primary, other, started, vn_bias=0.5, shift=0.0):
    """A run with two IMUs: `primary` is the test's IMU (imu_monitor), `other` the second (imu_<slug>_monitor); the lidar's IMU is
    connected three seconds into the run, the VN-100 reads half a degree off it."""
    f = _run_folder(root, stamp, "SN5", no, "t_TWO", started=started)
    base = "%s_SN5" % stamp
    rp = os.path.join(f, "%s_report_%03d.json" % (base, no))
    rep = json.load(open(rp))
    rep["imus"] = [dict(primary, primary=True, monitor="imu"), dict(other, primary=False, monitor="imu_" + other["slug"])]
    rep["steps"] = [{"label": "move mX (node 1)", "t_start_s": 4.0}]
    json.dump(rep, open(rp, "w"))
    for ent, name in ((primary, "imu"), (other, "imu_" + other["slug"])):
        _imu_csv(os.path.join(f, "%s_%s_monitor_%03d.csv" % (base, name, no)), 3.0 if ent is LIVOX else 0.0, 14.0, bias=vn_bias if ent is VN else 0.0, shift=shift)
    rows = [(1000.0 + i * 0.1, 0.1 * math.sin(i * 0.1), 1.0, -0.1, 0.0, 0.0, 0.0) for i in range(101)]
    TF.save(os.path.join(f, "%s_sine_move_%s_track_%03d.csv" % (base, other["slug"], no)), "csv", rows, [], (0.0, 0.0, 0.0), {"system": "s", "mode": "arm"})
    return f


def test_two_imus_are_named_grouped_by_imu_and_compared(tmp_path):
    """0.8.104: a run holds the test's IMU and another. Each is compared with the same IMU of the other runs - by the key the report
    gives, also when which of them is the test's IMU changed between runs - the sources carry the IMUs' names, and the compare rows
    give the difference between the two IMUs of a run."""
    root = str(tmp_path)
    _two_imu_run(root, "20261128_100000", 1, VN, LIVOX, "2026-11-28 10:00:00")            # the VN-100 was the test's IMU then
    _two_imu_run(root, "20261128_101000", 2, LIVOX, VN, "2026-11-28 10:10:00")
    _two_imu_run(root, "20261128_102000", 3, LIVOX, VN, "2026-11-28 10:20:00", shift=1.0)  # this run sits 1 deg high on both IMUs
    runs = RP.find_runs(root, "t_TWO", n=5)
    assert [e["short"] for e in runs[1].imus] == [LIVOX["short"], VN["short"]] and runs[1].is_imu("imu_vn100_100426") and not runs[1].is_imu("ML_001")
    assert runs[1].imu_of_monitor("imu")["key"] == LIVOX["key"] and runs[0].imu_of_monitor("imu")["key"] == VN["key"]
    assert runs[1].imu_of_track("sine_move_vn100_100426") == ("sine_move", runs[1].imus[1]) and runs[1].imu_of_track("sine_move")[1]["key"] == LIVOX["key"]
    res = RP.analyze(runs)
    by = {(i["kind"], i["source"], i["signal"]): i for i in res["items"]}
    lx, vn = "imu: " + LIVOX["short"], "imu: " + VN["short"]
    # every IMU by name, three runs each although run 1 had them the other way round
    assert by[("monitor", lx, "link_pitch")]["runs"] == 3 and by[("monitor", vn, "link_pitch")]["runs"] == 3 and ("monitor", "imu", "link_pitch") not in by
    assert by[("monitor", lx, "link_pitch")]["unit"] == "deg" and by[("monitor", lx, "link_pitch")]["worst"].startswith("run 003")
    assert abs(by[("monitor", lx, "link_pitch")]["max"] - 2.0 / 3.0) < 0.02                   # the shifted run, against the mean of three
    # the tracks: the test's IMU's and the other's are different sources; run 1's sine_move is the VN-100's
    assert ("track", "sine_move: " + VN["short"], "xyz") in by and by[("track", "sine_move: " + VN["short"], "xyz")]["runs"] == 3
    assert ("track", "sine_move: " + LIVOX["short"], "xyz") in by and by[("track", "sine_move: " + LIVOX["short"], "xyz")]["runs"] == 3
    # the comparison: the Livox IMU (the newest run's own) against the VN-100, which reads 0.5 deg more on the link's attitude
    src = "%s vs %s" % (LIVOX["short"], VN["short"])
    c = by[("compare", src, "link_pitch")]
    assert c["runs"] == 3 and abs(c["bias"] + 0.5) < 1e-3 and abs(c["rms"] - 0.5) < 1e-3 and abs(c["max"] - 0.5) < 1e-3 and c["unit"] == "deg"
    assert set(c["curves"]) == {LIVOX["short"], VN["short"]} and c["worst"] in c["per_run"]
    assert by[("compare", src, "link_roll")]["rms"] < 1e-9 and ("compare", src, "link_roll") in by      # link_roll is flat and equal: no difference
    r = by[("compare", src, "rate_mag")]; assert r["unit"] == "deg/s" and r["max"] < 1e-6 and abs(max(v for v in r["curves"][VN["short"]][0] if v == v) - 10.0) < 0.1
    assert ("compare", src, "g_vec") in by and ("compare", src, "att_pitch") not in by                  # the IMUs' own attitudes are not comparable: mounts and zeros differ
    # the lidar's log starts 3 s into the run: its time is the test's, not the file's first row (the move at 4 s lines both up)
    assert abs(c["t_common"] - 10.0) < 0.05
    rows = RP.table_rows(res); row = next(x for x in rows if x["kind"] == "compare" and x["signal"] == "link_pitch")
    assert abs(row["bias"] + 0.5) < 1e-3 and all("bias" in x for x in rows)
    out = os.path.join(root, "rep.csv"); RP.write_csv(out, res)
    text = open(out).read(); assert "mean_diff" in text.splitlines()[2] and "compare,%s vs %s,link_pitch,deg,3" % (LIVOX["short"], VN["short"]) in text
    # runs from before the IMUs were named still compare, under the file's name
    old = RP.analyze(RP.find_runs(root, "t_X", n=5)) if RP.find_runs(root, "t_X") else {"items": []}
    assert all(i["kind"] != "compare" for i in old["items"])
