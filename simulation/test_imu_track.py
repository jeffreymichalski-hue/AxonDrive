"""imu_track: the IMU recorder behind the Analyze window's IMU view - the channels from a reading, the g forces and their statistics,
the raw / calibrated / zero-corrected attitudes, the dead reckoning, the history and its CSV. No Tk, no threads."""
import math
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import imu_track as IT, sensors as S, analysis as AN    # noqa: E402

G = S.G
I3 = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]


class FakeImu:
    """An IMU that reports what it is told: rpy as reported, accel as read, a line counter so repeats are seen."""
    def __init__(self, kind="vn100_serial", ref=None):
        self.kind = kind; self.host = "fake"; self.ref = ref or I3; self.n = 0
        self.rpy = (0.0, 0.0, 0.0); self.accel = [0.0, 0.0, -G]; self.gyro = [0.0, 0.0, 0.0]; self.ok = True

    def read(self):
        self.n += 1
        return {"ok": self.ok, "rpy": self.rpy, "accel": list(self.accel), "gyro": list(self.gyro), "packets": (self.n, 0, 0)}

    def read_ref_frame(self):
        return [row[:] for row in self.ref]


def _run(tr, imu, t0, t1, dt=0.01):
    t = t0; v = None
    while t < t1 - 1e-9:
        t += dt; v = tr.feed(t, imu.read())
    return v, t


def test_at_rest_the_g_force_is_one_on_z_and_the_linear_part_nothing():
    imu = FakeImu(); tr = IT.ImuTrack(imu, sign=-1); tr.refresh_ref_frame(); tr.reset(0.0)
    v, t = _run(tr, imu, 0.0, 1.0)
    assert abs(v["g_z"] + 1.0) < 1e-6 and abs(v["g_vec"] - 1.0) < 1e-6 and abs(v["gl_vec"]) < 1e-9       # as read: -1 g on z (specific force); the vector 1 g
    assert abs(v["lin_z"]) < 1e-9 and v["vel_z"] == 0.0 and v["pos_z"] == 0.0
    st = tr.stat_table()
    assert st["g"]["z"]["min"] == st["g"]["z"]["max"] == -1.0 and abs(st["g"]["vec"]["mean"] - 1.0) < 1e-9 and st["gl"]["vec"]["max"] < 1e-9
    assert st["g"]["z"]["n"] == 100
    # a board's IMU reports gravity instead (+g on z): the g force as read is +1, the linear part still nothing
    imu2 = FakeImu(kind="vn100"); imu2.accel = [0.0, 0.0, G]; tr2 = IT.ImuTrack(imu2); tr2.refresh_ref_frame(); tr2.reset(0.0)
    v, _ = _run(tr2, imu2, 0.0, 0.5)
    assert tr2.sign == 1 and abs(v["g_z"] - 1.0) < 1e-6 and abs(v["gl_vec"]) < 1e-9 and abs(v["lin_z"]) < 1e-9


def test_the_sign_is_found_from_the_sensor_near_level():
    imu = FakeImu(kind="vn100_serial"); imu.accel = [0.0, 0.0, G]                                      # a sensor of a kind listed as specific force that reports gravity
    tr = IT.ImuTrack(imu); tr.refresh_ref_frame(); tr.reset(0.0); v, _ = _run(tr, imu, 0.0, 0.2)
    assert tr.sign == 1 and abs(v["lin_z"]) < 1e-9


def test_tilted_at_rest_the_linear_acceleration_is_still_nothing():
    imu = FakeImu(); tr = IT.ImuTrack(imu, sign=-1); tr.refresh_ref_frame(); tr.reset(0.0)
    for rpy in ((0, 90, 0), (-90, 0, 0), (30, 20, 45), (180, 0, 0)):
        R = S.rpy_to_matrix(*rpy); gb = S.apply(S.transpose(R), (0.0, 0.0, G))
        imu.rpy = rpy; imu.accel = [-x for x in gb]                                                     # the specific force: minus gravity in the body
        v, _ = _run(tr, imu, tr._last_t or 0.0, (tr._last_t or 0.0) + 0.3)
        assert abs(v["g_vec"] - 1.0) < 1e-6 and abs(v["gl_vec"]) < 1e-6 and max(abs(v[k]) for k in ("lin_x", "lin_y", "lin_z")) < 1e-6, rpy
        assert abs(v["att_pitch_deg"] - rpy[1]) < 1e-6


def test_dead_reckoning_integrates_the_linear_acceleration():
    imu = FakeImu(); tr = IT.ImuTrack(imu, sign=-1); tr.refresh_ref_frame(); tr.reset(0.0)
    _run(tr, imu, 0.0, 0.6)                                                                             # still through the bias window
    assert tr._bias_until is None and max(abs(b) for b in tr.bias) < 1e-9
    imu.accel = [0.0, 0.0, -G - 1.0]                                                                   # 1 m/s2 upward (z down: -1)
    v, t = _run(tr, imu, 0.6, 1.6)
    assert abs(v["lin_z"] + 1.0) < 1e-9 and abs(v["gl_z"] + 1.0 / G) < 1e-9
    assert abs(v["vel_z"] + 1.0) < 0.02 and abs(v["pos_z"] + 0.5) < 0.02                                # v = a t, p = a t^2 / 2
    imu.accel = [0.0, 0.0, -G]
    v, t = _run(tr, imu, 1.6, 2.6)
    assert abs(v["vel_z"] + 1.0) < 0.02 and abs(v["pos_z"] + 1.5) < 0.03                                # coasting at 1 m/s
    pts = tr.track(5.0); assert len(pts) > 100 and pts[-1][2] < -1.4
    tr.reset(t); assert tr.vel == [0.0, 0.0, 0.0] and tr.pos == [0.0, 0.0, 0.0] and tr.stats["gl_z"].n == 0
    # a bias is taken from the half second after Reset: a steady offset then reads as nothing
    imu.accel = [0.2, 0.0, -G]; v, t = _run(tr, imu, t, t + 1.5)
    assert abs(tr.bias[0] - 0.2) < 1e-6 and abs(v["lin_x"]) < 1e-6 and abs(v["vel_x"]) < 1e-6


def test_raw_calibrated_and_zero_corrected_attitudes():
    C = S.mount_rotation(0, 0, 90)                                                                      # stored by the calibration: Yaw 90 ...
    Z = S._mul(C, S._rot("x", 10.0))                                                                    # ... and a zero folded in after it
    imu = FakeImu(ref=Z); imu.accel = [0.0, 0.0, -G]
    tr = IT.ImuTrack(imu, sign=-1, cal_frame=C); tr.refresh_ref_frame(); tr.reset(0.0)
    v, _ = _run(tr, imu, 0.0, 0.1)
    assert abs(v["att_roll_deg"]) < 1e-9 and abs(v["att_yaw_deg"]) < 1e-9                               # zero corrected: as reported, 0 / 0 / 0
    assert abs(v["raw_yaw_deg"] - 90) < 1e-6 and abs(v["raw_roll_deg"] - 10) < 1e-6                     # raw = reported * Z: the sensor's own axes - the quarter turn and the tilt
    er, ep, ey = S.quat_to_rpy(*S.matrix_to_quat(S._mul(Z, S.transpose(C))))                            # calibrated, not zeroed = raw * C^T: only the zero's part remains
    assert abs(v["cal_roll_deg"] - er) < 1e-6 and abs(v["cal_pitch_deg"] - ep) < 1e-6 and abs(v["cal_yaw_deg"] - ey) < 1e-6
    assert abs(math.degrees(math.acos(max(-1.0, min(1.0, (S._mul(Z, S.transpose(C))[0][0] + S._mul(Z, S.transpose(C))[1][1] + S._mul(Z, S.transpose(C))[2][2] - 1) / 2)))) - 10.0) < 1e-6   # a 10 degree turn
    imu.rpy = (0.0, 20.0, 0.0); v, _ = _run(tr, imu, 0.1, 0.2)                                           # the sensor turns: every attitude turns with it
    er, ep, ey = S.quat_to_rpy(*S.matrix_to_quat(S._mul(S.rpy_to_matrix(0, 20, 0), Z)))
    assert abs(v["raw_pitch_deg"] - ep) < 1e-6 and abs(v["raw_yaw_deg"] - ey) < 1e-6 and abs(v["att_pitch_deg"] - 20) < 1e-9
    tr.set_cal_frame(None); v, _ = _run(tr, imu, 0.2, 0.3)
    assert abs(v["cal_yaw_deg"] - v["raw_yaw_deg"]) < 1e-9                                               # no calibration frame on record: calibrated = raw


def test_a_repeated_sample_is_not_recorded_twice():
    imu = FakeImu(); tr = IT.ImuTrack(imu, sign=-1); tr.refresh_ref_frame(); tr.reset(0.0)
    r = imu.read(); assert tr.feed(0.01, r) is not None and tr.feed(0.02, r) is None and tr.samples == 1
    r["ok"] = False; assert tr.feed(0.03, r) is None and tr.ok is False
    sim = S.SimImu(); tr2 = IT.ImuTrack(sim); tr2.refresh_ref_frame(); tr2.reset(0.0)
    assert tr2.feed(0.01, sim.read()) is not None and tr2.feed(0.02, sim.read()) is not None             # the simulated IMU counts no lines: every read is new


def test_history_window_span_rate_and_csv():
    imu = FakeImu(); tr = IT.ImuTrack(imu, sign=-1); tr.refresh_ref_frame(); tr.reset(0.0)
    _run(tr, imu, 0.0, 20.0, dt=0.01)
    assert abs(tr.history_span_s() - 19.99) < 0.02 and abs(tr.hist.rate() - 100.0) < 1.0
    t_rel, ser = tr.history_window(["g_z", "pos_x"], 0.0, 5.0)
    assert t_rel and t_rel[-1] <= 0.0 and t_rel[0] >= -5.01 and len(ser["g_z"]) == len(t_rel) and all(abs(v + 1.0) < 1e-9 for v in ser["g_z"])
    t_rel, ser = tr.history_window(["g_z"], 0.0, 20.0, max_points=200)                                 # decimated by min / max pairs
    assert 200 <= len(t_rel) <= 410 and len(ser["g_z"]) == len(t_rel)
    t_rel, ser = tr.history_window(["g_z"], 10.0, 2.0)                                                 # a window 10 s back
    assert -12.01 <= t_rel[0] and t_rel[-1] <= -9.99
    assert set(tr.hist.last(IT.NAMES)) == set(IT.NAMES)
    tmp = tempfile.mkdtemp(); path = os.path.join(tmp, "imu.csv")
    n = tr.save_history_csv(path); assert n == 2000
    t, cols = AN.read_csv(path)
    assert len(t) == 2000 and list(cols) == IT.NAMES and abs(t[-1] - 19.99) < 0.02 and abs(cols["g_z"][5] + 1.0) < 1e-6
    assert IT.describe("g_vec")["unit"] == "g" and IT.describe("pos_z")["group"].startswith("Position estimate")
    cat = IT.catalog(); assert list(cat) == IT.GROUPS and sum(len(v) for v in cat.values()) == len(IT.NAMES)
    assert IT.preset("Track") == ["pos_x", "pos_y", "pos_z"] and IT.preset("nothing") == []


def test_the_thread_samples_the_simulated_imu():
    import time
    sim = S.SimImu(); tr = IT.ImuTrack(sim, rate_hz=200.0); tr.start()
    try:
        t0 = time.monotonic()
        while tr.samples < 20 and time.monotonic() - t0 < 3.0:
            time.sleep(0.02)
        assert tr.samples >= 20 and tr.ok and tr.running and tr.ref_frame is not None
        st = tr.stat_table(); assert abs(st["g"]["vec"]["mean"] - 1.0) < 0.02 and st["gl"]["vec"]["max"] < 0.05
    finally:
        tr.stop()
    time.sleep(0.05); n = tr.samples; time.sleep(0.1); assert tr.samples == n and not tr.running
