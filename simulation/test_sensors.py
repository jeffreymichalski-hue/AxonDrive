"""The sensor layer: IMU detection, the VN100 decode, the firmware's read/write/verify commands against the simulator, and the
QGroundControl-style calibration math (mount orientations, six-side fit, gyro bias, level trim)."""
import math
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import sensors as S
from src.master import AxonMaster, SimBackend


def test_detection_and_fields():
    assert S.detect(["actuator__position__fxp_rad", "imu__quaternion_w__x"]) == "vn100"
    assert S.detect(["imu__accel_x__mps2", "imu__gyro_z__radps"]) == "spi_imu"
    assert S.detect(["actuator__position__fxp_rad"]) is None
    assert all(n in S.ALL_FIELDS for n in ("imu__delta_vel_x__mps", "imu__quaternion_w__x", "imu__accel_x__mps2"))


def test_math():
    for name, R in S.MOUNT_ORIENTATIONS.items():
        assert S.is_rotation(R), name
    assert [round(v, 6) for v in S.quat_to_rpy(*S.rpy_to_quat(12.5, -7.0, 110.0))] == [12.5, -7.0, 110.0]
    # the six-side fit recovers a known mounting from noisy gravity captures
    R = S.MOUNT_ORIENTATIONS["ROTATION_PITCH_90"]
    random.seed(3)
    expected = [e for _, _, e in S.SIX_SIDES]
    measured = [[v + random.gauss(0, 0.03) for v in S.apply(S.transpose(R), e)] for e in expected]
    F = S.fit_rotation(measured, expected)
    assert S.is_rotation(F) and max(abs(F[i][j] - R[i][j]) for i in range(3) for j in range(3)) < 0.01
    # level trim takes a slightly tilted gravity to straight down
    g = S.apply(S.level_trim([0.5, -0.3, 9.7]), [0.5, -0.3, 9.7]); assert abs(g[0]) < 1e-6 and abs(g[1]) < 1e-6 and g[2] > 9.7
    assert S.gyro_bias([(0.01, -0.02, 0.0), (0.03, 0.0, 0.0)]) == (0.02, -0.01, 0.0)
    assert S.stillness([(0, 0, 0.1), (0, 0, 0.12)]) < 0.03
    try:
        S.fit_rotation([[1, 0, 0]], [[1, 0, 0]]); raise AssertionError("one capture accepted")
    except ValueError:
        pass


def _avg(imu, n=15):
    acc = [0.0, 0.0, 0.0]; gy = [0.0, 0.0, 0.0]; r = None
    for _ in range(n):
        r = imu.read(); acc = [a + b for a, b in zip(acc, r["accel"])]; gy = [a + b for a, b in zip(gy, r["gyro"])]; time.sleep(0.01)
    return [a / n for a in acc], [g / n for g in gy], r["rpy"]


def test_vn100_on_the_simulator_is_a_bench_to_calibrate():
    """The simulated IMU is mounted yawed 90 deg with a 1.5 deg roll error and has a gyro bias, none of which the stored calibration knows:
    the six placements recover the mounting, the hold-still capture the bias, and the level trim the residual."""
    m = AxonMaster(SimBackend(linear=False)); m.open_and_scan(); m.select(0); assert m.start()
    try:
        time.sleep(0.3)
        imus = S.find_imus([{"master": m, "cfg": None, "node": 1}])
        assert len(imus) == 1 and imus[0].kind == "vn100"
        imu = imus[0]; r = imu.read()
        assert r["ok"] and r["config"] == 1 and r["faults"] == [] and imu.identity()["serial"] == 100425
        acc, gy, rpy = _avg(imu)
        assert abs(acc[2] - S.G) < 0.1 and abs(rpy[0] - 1.5) < 0.3 and abs(rpy[2] - 90) < 0.5     # uncalibrated: the true mounting shows
        assert abs(gy[0] - 0.012) < 0.003 and abs(gy[1] + 0.008) < 0.003                               # the true bias shows
        assert S.flat(imu.read_ref_frame()) == [1, 0, 0, 0, 1, 0, 0, 0, 1]
        # six placements, as the page's buttons set them
        poses = {"level": (0, 0, 0), "upside down": (180, 0, 0), "nose up": (0, 90, 0), "nose down": (0, -90, 0), "left side": (-90, 0, 0), "right side": (90, 0, 0)}
        meas = []
        for name, _, e in S.SIX_SIDES:
            m.b.imu_pose = list(poses[name]); time.sleep(0.05); meas.append(_avg(imu)[0])
        R = S.fit_rotation(meas, [e for _, _, e in S.SIX_SIDES])
        assert max(abs(R[i][j] - m.b.imu_true_mount[i][j]) for i in range(3) for j in range(3)) < 0.01
        assert imu.write_ref_frame(R) and abs(m.b.imu_nvm["imu__ref_frame__r01"] - R[0][1]) < 1e-6
        m.b.imu_pose = [0, 0, 0]; time.sleep(0.05); acc, gy, rpy = _avg(imu)
        assert abs(rpy[0]) < 0.3 and abs(rpy[1]) < 0.3 and abs(rpy[2]) < 0.5                            # calibrated: level reads level
        m.b.imu_pose = [10, 5, 30]; time.sleep(0.05); _, _, rpy = _avg(imu)
        assert [round(v) for v in rpy] == [10, 5, 30]
        # gyro bias
        gain = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
        assert imu.write_gyro_cal(gain, list(gy)); time.sleep(0.05); _, gy2, _ = _avg(imu, 30)
        assert all(abs(v) < 0.002 for v in gy2)
        # the firmware's commands round-trip and the guard holds
        assert imu.verify_ref_frame()
        try:
            imu.write_ref_frame([[1, 0, 0], [0, 1, 0], [0, 0, 2]]); raise AssertionError("a non-rotation was written")
        except ValueError:
            pass
    finally:
        m.stop()


def test_signal_catalog_has_the_imu():
    from src import signals as SIG
    c = SIG.catalog(["imu__delta_vel_x__mps", "imu__c1_gyro_x__radps__c2_delta_theta_x__deg", "imu__quaternion_w__x", "imu__packets_dropped__x", "actuator__position__fxp_rad"], "rotary")
    assert "Sensors" in c and [g for g in c["Sensors"]] == ["IMU acceleration", "IMU rate", "IMU attitude", "IMU health"]
    assert c["Sensors"]["IMU rate"][0]["label"] == "IMU gyro x" and c["Sensors"]["IMU rate"][0]["unit"] == "rad/s"
    assert SIG.preset("IMU", [n for n, _, _ in S.FIELDS_VN100]) == ["imu__delta_vel_x__mps", "imu__delta_vel_y__mps", "imu__delta_vel_z__mps",
                                                                       "imu__c1_gyro_x__radps__c2_delta_theta_x__deg", "imu__c1_gyro_y__radps__c2_delta_theta_y__deg",
                                                                       "imu__c1_gyro_z__radps__c2_delta_theta_z__deg"]


if __name__ == "__main__":
    for n, f in sorted(globals().items()):
        if n.startswith("test_") and callable(f):
            f(); print("ok", n)
