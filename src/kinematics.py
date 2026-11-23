"""The robot's kinematic chain (0.8.81): where the IMU is and how it moves when the motors do. Standard library only.

A small tree in the robot frame - the origin at the hip rotary's center of rotation, X to the right, Y up, Z out of the torso (the
way the torso faces; right-handed). Each joint has an origin and an axis in that frame and is driven by a motor: a revolute joint
by the motor's angle (rad, from the center found by Find Home), a bow joint by a linear pair through a pushrod - angle = travel /
arm (the actuator's moment arm about the pivot). The IMU is a point on the last link. The model lives in the system configuration
("robot_model"); DEFAULT is the torso rig: the hip yaw at the origin, the bow pivot 50 mm up, the IMU at (0, 1200, +100) mm. The actuator's
arm (150 mm) is a placeholder until a URDF or the Joints page carries the measured value.

The simulator's external VN-100 rides this chain (sensors.SimImu), and the Monitor shows the 3-D track and the arm-mode lever in this
frame. The tracker (imu_track) works in its own world frame - x forward, y right, z down - and robot_to_track / track_to_robot
convert: forward is the robot's +Z, right its +X, down its -Y."""
import math
from typing import Dict, List, Optional, Sequence, Tuple

Vec = List[float]
Mat = List[List[float]]

DEFAULT = {
    "frame": "origin at the hip rotary's center of rotation; X right, Y up, Z out of the torso",
    "joints": [
        {"id": "hip_yaw", "label": "Hip rotation", "motor": "MR_003", "type": "revolute", "origin_mm": [0.0, 0.0, 0.0], "axis": [0.0, 1.0, 0.0]},
        {"id": "bow", "label": "Torso bow", "motors": ["ML_001", "ML_002"], "type": "pushrod", "origin_mm": [0.0, 50.0, 0.0], "axis": [1.0, 0.0, 0.0],
         "arm_mm": 150.0, "note": "arm_mm is a placeholder: the actuator's moment arm about the pivot (travel / arm = bow angle)"},
    ],
    "imu": {"mount_mm": [0.0, 1200.0, 100.0], "link": "bow"},
}


def load(d: Optional[Dict]) -> Dict:
    """The model from the system configuration's "robot" (missing parts filled from DEFAULT)."""
    out = {"frame": DEFAULT["frame"], "joints": [dict(j) for j in DEFAULT["joints"]], "imu": dict(DEFAULT["imu"])}
    if isinstance(d, dict):
        if isinstance(d.get("frame"), str):
            out["frame"] = d["frame"]
        if isinstance(d.get("joints"), list) and d["joints"]:
            out["joints"] = [dict(j) for j in d["joints"] if isinstance(j, dict)]
        if isinstance(d.get("imu"), dict):
            out["imu"].update(d["imu"])
    for j in out["joints"]:
        j.setdefault("type", "revolute"); j.setdefault("origin_mm", [0.0, 0.0, 0.0]); j.setdefault("axis", [0.0, 1.0, 0.0])
        if j["type"] == "pushrod":
            j.setdefault("arm_mm", 150.0)
    return out


# ------------------------------------------------------------------------------------------------------------ vectors
def _rot_axis(axis: Sequence[float], angle: float) -> Mat:
    """Rodrigues: the rotation of angle (rad) about axis (any length)."""
    n = math.sqrt(sum(a * a for a in axis)) or 1.0
    x, y, z = (a / n for a in axis)
    c, s = math.cos(angle), math.sin(angle); C = 1.0 - c
    return [[c + x * x * C, x * y * C - z * s, x * z * C + y * s],
            [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
            [z * x * C - y * s, z * y * C + x * s, c + z * z * C]]


def _mul(a: Mat, b: Mat) -> Mat:
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _apply(m: Mat, v: Sequence[float]) -> Vec:
    return [sum(m[i][k] * v[k] for k in range(3)) for i in range(3)]


def _transpose(m: Mat) -> Mat:
    return [[m[j][i] for j in range(3)] for i in range(3)]


IDENTITY = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
# robot (X right, Y up, Z out) -> tracker world (x forward, y right, z down): x = Z, y = X, z = -Y
C_ROBOT_TO_TRACK = [[0.0, 0.0, 1.0], [1.0, 0.0, 0.0], [0.0, -1.0, 0.0]]
C_TRACK_TO_ROBOT = _transpose(C_ROBOT_TO_TRACK)


def robot_to_track(p: Sequence[float]) -> Vec:
    return _apply(C_ROBOT_TO_TRACK, p)


def track_to_robot(p: Sequence[float]) -> Vec:
    return _apply(C_TRACK_TO_ROBOT, p)


# ------------------------------------------------------------------------------------------------------------ the chain
def joint_angles(model: Dict, positions: Dict[str, float]) -> Dict[str, float]:
    """Each joint's angle (rad) from the motors' positions relative to their centers ({motor id: rad for a rotary, m for a linear}).
    A joint whose motor is not there reads 0."""
    out = {}
    for j in model["joints"]:
        if j.get("type") == "pushrod":
            ids = j.get("motors") or ([j["motor"]] if j.get("motor") else [])
            travel = [positions[i] for i in ids if i in positions]
            trav = (sum(travel) / len(travel)) if travel else 0.0                     # m: the pair moves together
            arm = float(j.get("arm_mm", 150.0) or 150.0) / 1000.0
            out[j["id"]] = trav / arm if arm else 0.0
        else:
            out[j["id"]] = float(positions.get(j.get("motor", ""), 0.0))
    return out


def imu_pose(model: Dict, angles: Dict[str, float]) -> Tuple[Mat, Vec]:
    """The IMU's orientation (robot <- IMU link, 3 x 3) and position (mm, robot frame) for the joint angles: the chain's joints in
    order, each turning everything above it about its own origin."""
    R = IDENTITY
    p = list(model["imu"]["mount_mm"])
    for j in reversed(model["joints"]):                                              # the joint nearest the IMU first, down to the root
        a = float(angles.get(j["id"], 0.0))
        if a == 0.0:
            continue
        Rj = _rot_axis(j["axis"], a); o = j["origin_mm"]
        p = [oi + v for oi, v in zip(o, _apply(Rj, [pi - oi for pi, oi in zip(p, o)]))]
        R = _mul(Rj, R)
    return R, p


def positions_from_app(app) -> Dict[str, float]:
    """{motor id: position relative to its center} from the application's selected motors (rad for a rotary, m for a linear)."""
    out = {}
    for mo in getattr(app, "motors", []) or []:
        cfg = mo.get("cfg"); m = mo.get("master")
        if cfg is None or m is None or not getattr(cfg, "id", ""):
            continue
        pos = None
        t = getattr(m, "telemetry", None) or {}
        for k in ("actuator__position__fxp_rad", "actuator__position__m__fxp", "position_rad"):
            if isinstance(t.get(k), (int, float)):
                pos = float(t[k]); break
        if pos is None:
            b = getattr(m, "backend", None)
            pos = float(getattr(b, "pos", 0.0) or 0.0) if b is not None else 0.0
        try:
            center = float(app._center_for(m))
        except Exception:
            center = 0.0
        out[cfg.id] = pos - center
    return out


def model_of(app) -> Dict:
    """The application's model: the system configuration's "robot", else DEFAULT."""
    try:
        return load(getattr(getattr(app, "syscfg", None), "robot_model", None))
    except Exception:
        return load(None)


def describe(model: Dict) -> str:
    """One line per joint and the IMU, for the log and the help."""
    lines = [model.get("frame", "")]
    for j in model["joints"]:
        drive = ("%s, pushrod arm %g mm" % (" + ".join(j.get("motors") or []), j.get("arm_mm", 0))) if j.get("type") == "pushrod" else j.get("motor", "")
        lines.append("%s (%s): origin %s mm, axis %s, driven by %s" % (j.get("label", j["id"]), j["id"], j["origin_mm"], j["axis"], drive))
    lines.append("IMU at %s mm on the %s link" % (model["imu"]["mount_mm"], model["imu"].get("link", "last")))
    return "\n".join(lines)
