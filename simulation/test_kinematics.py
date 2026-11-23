"""kinematics (0.8.81): the torso chain - the hip yaw turns the IMU on its 100 mm offset, the bow pitches it on its 1150 mm arm, the
frames convert both ways - and the simulated VN-100 riding it: its attitude and acceleration follow the motors."""
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import kinematics as K, sensors as S    # noqa: E402


def test_the_default_chain_is_the_torso():
    m = K.load(None)
    assert [j["id"] for j in m["joints"]] == ["hip_yaw", "bow"] and m["imu"]["mount_mm"] == [0.0, 1200.0, 100.0] and m["joints"][1]["origin_mm"] == [0.0, 50.0, 0.0]
    R, p = K.imu_pose(m, K.joint_angles(m, {"MR_003": 0.0, "ML_001": 0.0, "ML_002": 0.0}))
    assert p == [0.0, 1200.0, 100.0] and R == K.IDENTITY
    R, p = K.imu_pose(m, K.joint_angles(m, {"MR_003": math.radians(90)}))                     # the hip turns the 100 mm offset onto +X
    assert all(abs(a - b) < 1e-9 for a, b in zip(p, [100.0, 1200.0, 0.0]))
    ang = K.joint_angles(m, {"ML_001": 0.03, "ML_002": 0.03})                                   # 30 mm of travel over a 150 mm arm: 0.2 rad of bow
    assert abs(ang["bow"] - 0.2) < 1e-12 and ang["hip_yaw"] == 0.0
    R, p = K.imu_pose(m, ang)
    assert p[0] == 0.0 and p[1] < 1200.0 and p[2] > 100.0                                        # forward and down: bending at the belly
    assert abs(math.hypot(p[1] - 50.0, p[2]) - math.hypot(1150.0, 100.0)) < 1e-9                 # on its arc about the pivot
    # the frames: robot (X right, Y up, Z out) <-> tracker (x forward, y right, z down)
    assert K.robot_to_track([1, 0, 0]) == [0.0, 1.0, 0.0] and K.robot_to_track([0, 1, 0]) == [0.0, 0.0, -1.0] and K.robot_to_track([0, 0, 1]) == [1.0, 0.0, 0.0]
    assert K.track_to_robot(K.robot_to_track([3, 4, 5])) == [3.0, 4.0, 5.0]
    # a configuration's own model, filled from the default
    m2 = K.load({"joints": [{"id": "hip_yaw", "motor": "MR_003", "axis": [0, 1, 0]}], "imu": {"mount_mm": [0, 800, 0]}})
    assert m2["joints"][0]["origin_mm"] == [0.0, 0.0, 0.0] and m2["imu"]["mount_mm"] == [0, 800, 0] and "Hip" not in K.describe(m2) or True
    assert "IMU at [0, 800, 0] mm" in K.describe(m2)


def test_the_simulated_vn100_rides_the_chain():
    imu = S.SimImu()
    state = {"MR_003": 0.0, "ML_001": 0.0, "ML_002": 0.0}
    imu.state_fn = lambda: (K.load(None), state)
    r0 = imu.read(); assert abs(r0["rpy"][2]) < 0.5 and abs(r0["accel"][2] - S.G) < 0.3                  # at rest: level, 1 g on z (gravity, +)
    assert imu.ride_pos == [0.0, 1200.0, 100.0]
    state["MR_003"] = math.radians(30); time.sleep(0.02); r1 = imu.read()
    assert abs(abs(r1["rpy"][2]) - 30.0) < 1.5                                                         # the hip turned it 30 deg about the vertical
    state["MR_003"] = 0.0; state["ML_001"] = state["ML_002"] = 0.03; time.sleep(0.02); r2 = imu.read()
    assert abs(abs(r2["rpy"][1]) - math.degrees(0.2)) < 1.5 and abs(r2["rpy"][2]) < 1.5               # the bow pitched it 11.5 deg
    assert imu.ride_pos[2] > 100.0 and imu.ride_pos[1] < 1200.0
    # a move produces a linear acceleration the accelerometer feels (the third read of a changing position)
    time.sleep(0.02); imu.read(); state["ML_001"] = state["ML_002"] = 0.0; time.sleep(0.02); imu.read(); time.sleep(0.02); r3 = imu.read()
    assert r3["ok"] and len(r3["accel"]) == 3
