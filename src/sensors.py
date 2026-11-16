"""Sensors: the IMUs the robot's boards carry, seen through their EtherCAT fields.

A board that hosts an IMU publishes it in its telemetry (MISO) and keeps the IMU's calibration in its parameters; AxonDrive finds an IMU
by the field names it sees, reads it live, and runs the calibrations the way QGroundControl runs a vehicle's: a mount orientation, a
six-side orientation fit, a hold-still gyro bias, a level-horizon trim.

VN100 (VectorNav, on a UART of the hosting board; from the firmware driver vn100.cpp):
  telemetry   imu__delta_vel_{x,y,z}__mps, imu__delta_time__s, imu__c1_gyro_{x,y,z}__radps__c2_delta_theta_{x,y,z}__deg (gyro in output
              configuration 1, delta theta in 2), imu__quaternion_{x,y,z,w}__x, imu__timestamp__ns, imu__status__bits, imu__config_detected,
              imu__packets_sent__x, imu__packets_dropped__x, imu__rx_errors__x
  parameters  imu__ref_frame__r00..r22 (3x3 mounting rotation, row-major), imu__gyro_cal__gain00..gain22, imu__gyro_cal__bias_{x,y,z}
  services    imu__ref_frame__rw_cmd (IDLE / READ / WRITE / VERIFY), imu__gyro_cal__rw_cmd (IDLE / READ / WRITE),
              imu__serial_number, imu__firmware_version
  faults      bits of diag__status_1__x: IMU_REF_FRAME_UNKNOWN / MISSING / MISMATCH / INVALID
The command values and the status bit numbers are the firmware's; they are kept in one place below (CMD, STATUS1_BITS) to correct when the
board's definitions are in hand. The SPI IMUs (BMI330, ASM330LHHX) join when their board fields are known: add their names to KINDS.
"""
import math
import time
from typing import Dict, List, Optional, Tuple

G = 9.80665

# ----------------------------------------------------------------------------------------------------------------------- what an IMU looks like
KINDS = {
    "vn100": {"label": "VectorNav VN100", "detect": ("imu__quaternion_w__x", "imu__delta_vel_x__mps"), "bus": "UART"},
    "spi_imu": {"label": "SPI IMU (BMI330 / ASM330LHHX)", "detect": ("imu__accel_x__mps2", "imu__gyro_x__radps"), "bus": "SPI"},
    "vn100_serial": {"label": "VectorNav VN-100 (serial / USB)", "detect": (), "bus": "serial"},
}

# firmware enumerations (vn100.cpp): correct here if the board's header says otherwise
CMD = {"IDLE": 0, "READ": 1, "WRITE": 2, "VERIFY": 3}
STATUS1_BITS = {"IMU_REF_FRAME_UNKNOWN": 1 << 8, "IMU_REF_FRAME_MISSING": 1 << 9, "IMU_REF_FRAME_MISMATCH": 1 << 10, "IMU_REF_FRAME_INVALID": 1 << 11}
IMU_STATUS_BITS = {"IMU_NO_DATA": 1 << 0, "IMU_PACKET_DROPPED": 1 << 1}

REF_FRAME = ["imu__ref_frame__r%d%d" % (i, j) for i in range(3) for j in range(3)]
GYRO_GAIN = ["imu__gyro_cal__gain%d%d" % (i, j) for i in range(3) for j in range(3)]
GYRO_BIAS = ["imu__gyro_cal__bias_x", "imu__gyro_cal__bias_y", "imu__gyro_cal__bias_z"]

# the live fields, with the plain names and units the Monitor, the recording and AxonFleet show
FIELDS_VN100 = [
    ("imu__delta_vel_x__mps", "IMU delta velocity X", "m/s"), ("imu__delta_vel_y__mps", "IMU delta velocity Y", "m/s"), ("imu__delta_vel_z__mps", "IMU delta velocity Z", "m/s"),
    ("imu__delta_time__s", "IMU delta time", "s"),
    ("imu__c1_gyro_x__radps__c2_delta_theta_x__deg", "IMU gyro X", "rad/s"), ("imu__c1_gyro_y__radps__c2_delta_theta_y__deg", "IMU gyro Y", "rad/s"),
    ("imu__c1_gyro_z__radps__c2_delta_theta_z__deg", "IMU gyro Z", "rad/s"),
    ("imu__quaternion_x__x", "IMU quaternion x", ""), ("imu__quaternion_y__x", "IMU quaternion y", ""), ("imu__quaternion_z__x", "IMU quaternion z", ""),
    ("imu__quaternion_w__x", "IMU quaternion w", ""), ("imu__timestamp__ns", "IMU timestamp", "ns"), ("imu__status__bits", "IMU status", ""),
    ("imu__config_detected", "IMU output configuration", ""), ("imu__packets_sent__x", "IMU packets sent", ""), ("imu__packets_dropped__x", "IMU packets dropped", ""),
    ("imu__rx_errors__x", "IMU receive errors", ""),
]
FIELDS_SPI = [
    ("imu__accel_x__mps2", "IMU acceleration X", "m/s²"), ("imu__accel_y__mps2", "IMU acceleration Y", "m/s²"), ("imu__accel_z__mps2", "IMU acceleration Z", "m/s²"),
    ("imu__gyro_x__radps", "IMU gyro X", "rad/s"), ("imu__gyro_y__radps", "IMU gyro Y", "rad/s"), ("imu__gyro_z__radps", "IMU gyro Z", "rad/s"),
    ("imu__temperature__c", "IMU temperature", "C"),
]
ALL_FIELDS = {n: (lab, unit) for n, lab, unit in FIELDS_VN100 + FIELDS_SPI}

# QGroundControl's mount orientations as rotation matrices (sensor frame -> body frame, row-major); the names are theirs
def _rot(axis, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    if axis == "x":
        return [[1, 0, 0], [0, c, -s], [0, s, c]]
    if axis == "y":
        return [[c, 0, s], [0, 1, 0], [-s, 0, c]]
    return [[c, -s, 0], [s, c, 0], [0, 0, 1]]


def _mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


MOUNT_ORIENTATIONS = {
    "ROTATION_NONE": _rot("z", 0), "ROTATION_YAW_45": _rot("z", 45), "ROTATION_YAW_90": _rot("z", 90), "ROTATION_YAW_135": _rot("z", 135),
    "ROTATION_YAW_180": _rot("z", 180), "ROTATION_YAW_225": _rot("z", 225), "ROTATION_YAW_270": _rot("z", 270), "ROTATION_YAW_315": _rot("z", 315),
    "ROTATION_ROLL_180": _rot("x", 180), "ROTATION_ROLL_180_YAW_90": _mul(_rot("z", 90), _rot("x", 180)), "ROTATION_ROLL_180_YAW_180": _mul(_rot("z", 180), _rot("x", 180)),
    "ROTATION_ROLL_180_YAW_270": _mul(_rot("z", 270), _rot("x", 180)), "ROTATION_ROLL_90": _rot("x", 90), "ROTATION_ROLL_270": _rot("x", 270),
    "ROTATION_PITCH_90": _rot("y", 90), "ROTATION_PITCH_270": _rot("y", 270), "ROTATION_PITCH_180": _rot("y", 180),
}

# the six placements of the accelerometer calibration, as QGroundControl names them, with the gravity each should read in the body frame
# (z down: level reads +g on z)
SIX_SIDES = [("level", "Place the robot level, as it stands", (0.0, 0.0, G)), ("upside down", "Turn it upside down", (0.0, 0.0, -G)),
             ("nose up", "Stand it on its back, nose up", (-G, 0.0, 0.0)), ("nose down", "Nose down", (G, 0.0, 0.0)),
             ("left side", "On its left side", (0.0, -G, 0.0)), ("right side", "On its right side", (0.0, G, 0.0))]


# ----------------------------------------------------------------------------------------------------------------------- math
def quat_to_rpy(x, y, z, w) -> Tuple[float, float, float]:
    """Roll, pitch, yaw in degrees from a unit quaternion (body frame; aerospace sequence)."""
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    x, y, z, w = x / n, y / n, z / n, w / n
    roll = math.degrees(math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y)))
    sp = max(-1.0, min(1.0, 2 * (w * y - z * x)))
    pitch = math.degrees(math.asin(sp))
    yaw = math.degrees(math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)))
    return roll, pitch, yaw


def rpy_to_quat(roll_deg, pitch_deg, yaw_deg):
    r, p, y = (math.radians(v) / 2 for v in (roll_deg, pitch_deg, yaw_deg))
    cr, sr, cp, sp, cy, sy = math.cos(r), math.sin(r), math.cos(p), math.sin(p), math.cos(y), math.sin(y)
    return (sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy)


def rpy_to_matrix(roll_deg, pitch_deg, yaw_deg):
    """World <- body rotation for roll, pitch, yaw (deg), aerospace sequence."""
    return _mul(_mul(_rot("z", yaw_deg), _rot("y", pitch_deg)), _rot("x", roll_deg))


def matrix_to_quat(m):
    """(x, y, z, w) from a rotation matrix."""
    tr = m[0][0] + m[1][1] + m[2][2]
    if tr > 0:
        sq = math.sqrt(tr + 1.0) * 2; w = 0.25 * sq; x = (m[2][1] - m[1][2]) / sq; y = (m[0][2] - m[2][0]) / sq; z = (m[1][0] - m[0][1]) / sq
    elif m[0][0] > m[1][1] and m[0][0] > m[2][2]:
        sq = math.sqrt(1.0 + m[0][0] - m[1][1] - m[2][2]) * 2; w = (m[2][1] - m[1][2]) / sq; x = 0.25 * sq; y = (m[0][1] + m[1][0]) / sq; z = (m[0][2] + m[2][0]) / sq
    elif m[1][1] > m[2][2]:
        sq = math.sqrt(1.0 + m[1][1] - m[0][0] - m[2][2]) * 2; w = (m[0][2] - m[2][0]) / sq; x = (m[0][1] + m[1][0]) / sq; y = 0.25 * sq; z = (m[1][2] + m[2][1]) / sq
    else:
        sq = math.sqrt(1.0 + m[2][2] - m[0][0] - m[1][1]) * 2; w = (m[1][0] - m[0][1]) / sq; x = (m[0][2] + m[2][0]) / sq; y = (m[1][2] + m[2][1]) / sq; z = 0.25 * sq
    return (x, y, z, w)


def apply(matrix, v):
    return [sum(matrix[i][k] * v[k] for k in range(3)) for i in range(3)]


def transpose(m):
    return [[m[j][i] for j in range(3)] for i in range(3)]


def is_rotation(m, tol=1e-3) -> bool:
    """Orthonormal with determinant +1."""
    mt = transpose(m); p = _mul(m, mt)
    ident = all(abs(p[i][j] - (1.0 if i == j else 0.0)) < tol for i in range(3) for j in range(3))
    det = (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
    return ident and abs(det - 1.0) < tol


def flat(m) -> List[float]:
    return [m[i][j] for i in range(3) for j in range(3)]


def unflat(f) -> List[List[float]]:
    return [[float(f[3 * i + j]) for j in range(3)] for i in range(3)]


def fit_rotation(measured, expected):
    """The rotation R that best maps the measured vectors onto the expected ones (least squares; Kabsch, with a 3x3 SVD done by Jacobi
    iterations so no numpy is needed). measured and expected are lists of 3-vectors of equal length (the six gravity captures)."""
    n = len(measured)
    if n < 2:
        raise ValueError("at least two captures are needed")
    h = [[sum(measured[k][i] * expected[k][j] for k in range(n)) for j in range(3)] for i in range(3)]   # H = sum m e^T
    u, s, vt = _svd3(h)
    d = 1.0 if _det3(_mul(transpose(vt), transpose(u))) > 0 else -1.0
    dmat = [[1, 0, 0], [0, 1, 0], [0, 0, d]]
    return _mul(_mul(transpose(vt), dmat), transpose(u))                                  # R = V D U^T


def _det3(m):
    return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))


def _jacobi_eig(a, sweeps=50):
    """Eigen-decomposition of a symmetric 3x3: eigenvalues and the matrix of eigenvectors (columns)."""
    a = [row[:] for row in a]; v = [[1.0 if i == j else 0.0 for j in range(3)] for i in range(3)]
    for _ in range(sweeps):
        off = sum(a[i][j] ** 2 for i in range(3) for j in range(3) if i != j)
        if off < 1e-22:
            break
        for p in range(3):
            for q in range(p + 1, 3):
                if abs(a[p][q]) < 1e-30:
                    continue
                theta = (a[q][q] - a[p][p]) / (2 * a[p][q])
                t = (1.0 if theta >= 0 else -1.0) / (abs(theta) + math.sqrt(theta * theta + 1))
                c = 1 / math.sqrt(t * t + 1); s = t * c
                for k in range(3):
                    akp, akq = a[k][p], a[k][q]
                    a[k][p], a[k][q] = c * akp - s * akq, s * akp + c * akq
                for k in range(3):
                    apk, aqk = a[p][k], a[q][k]
                    a[p][k], a[q][k] = c * apk - s * aqk, s * apk + c * aqk
                for k in range(3):
                    vkp, vkq = v[k][p], v[k][q]
                    v[k][p], v[k][q] = c * vkp - s * vkq, s * vkp + c * vkq
    return [a[i][i] for i in range(3)], v


def _svd3(m):
    """m = U S V^T for a 3x3 via the eigen-decomposition of m^T m."""
    mtm = _mul(transpose(m), m)
    w, v = _jacobi_eig(mtm)
    order = sorted(range(3), key=lambda i: -w[i])
    v = [[v[r][i] for i in order] for r in range(3)]; s = [math.sqrt(max(w[i], 0.0)) for i in order]
    u_cols = []
    for i in range(3):
        col = apply(m, [v[r][i] for r in range(3)])
        nrm = math.sqrt(sum(c * c for c in col))
        u_cols.append([c / nrm for c in col] if nrm > 1e-12 else [1.0 if r == i else 0.0 for r in range(3)])
    u = [[u_cols[c][r] for c in range(3)] for r in range(3)]
    return u, s, transpose(v)


def level_trim(gravity_body):
    """The small rotation that makes the current (nearly level) pose read exactly level: maps the measured gravity direction onto +z."""
    gx, gy, gz = gravity_body
    n = math.sqrt(gx * gx + gy * gy + gz * gz) or 1.0
    a = [gx / n, gy / n, gz / n]; b = [0.0, 0.0, 1.0]
    v = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
    c = a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
    if c < -0.9999:
        return _rot("x", 180)
    vx = [[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]
    vx2 = _mul(vx, vx); k = 1.0 / (1.0 + c)
    return [[(1.0 if i == j else 0.0) + vx[i][j] + vx2[i][j] * k for j in range(3)] for i in range(3)]


def gyro_bias(samples) -> Tuple[float, float, float]:
    """Mean of still-samples of (gx, gy, gz)."""
    n = len(samples)
    if not n:
        return (0.0, 0.0, 0.0)
    return tuple(sum(s[i] for s in samples) / n for i in range(3))


def stillness(samples) -> float:
    """Peak-to-peak of the gyro samples' magnitude: the hold-still check (rad/s)."""
    if not samples:
        return 0.0
    mags = [math.sqrt(s[0] ** 2 + s[1] ** 2 + s[2] ** 2) for s in samples]
    return max(mags) - min(mags)


# ----------------------------------------------------------------------------------------------------------------------- the IMU on a board
def detect(field_names) -> Optional[str]:
    names = set(field_names)
    for kind, spec in KINDS.items():
        if any(n in names for n in spec["detect"]):
            return kind
    return None


class Imu:
    """One IMU seen through its hosting board's master: live values, health, calibration data and the firmware's read/write commands.
    Nothing here touches Tk; the page calls these from worker threads where they block (the commands wait for the firmware)."""

    def __init__(self, master, kind: str, host_label: str = ""):
        self.m = master
        self.kind = kind
        self.host = host_label
        self.fields = [n for n, _, _ in (FIELDS_VN100 if kind == "vn100" else FIELDS_SPI) if n in getattr(master.layout_in, "names", lambda: [])()] \
            if hasattr(master.layout_in, "names") else [n for n, _, _ in (FIELDS_VN100 if kind == "vn100" else FIELDS_SPI)]
        self.last = {}

    # ---- live
    def read(self) -> Dict:
        """Accel (m/s²), gyro (rad/s), quaternion, roll/pitch/yaw (deg), health, from the latest telemetry."""
        t = dict(getattr(self.m, "telemetry", {}) or {})
        out = {"kind": self.kind, "host": self.host, "ok": False}
        if self.kind == "vn100":
            dt = float(t.get("imu__delta_time__s", 0.0) or 0.0)
            dv = [float(t.get("imu__delta_vel_%s__mps" % a, 0.0) or 0.0) for a in "xyz"]
            cfg = int(t.get("imu__config_detected", 0) or 0)
            gf = [float(t.get("imu__c1_gyro_%s__radps__c2_delta_theta_%s__deg" % (a, a), 0.0) or 0.0) for a in "xyz"]
            if dt > 0:
                out["accel"] = [v / dt for v in dv]
                out["gyro"] = [math.radians(g) / dt for g in gf] if cfg == 2 else gf
            else:
                out["accel"] = [0.0, 0.0, 0.0]; out["gyro"] = gf if cfg != 2 else [0.0, 0.0, 0.0]
            q = [float(t.get("imu__quaternion_%s__x" % a, 0.0) or 0.0) for a in "xyzw"]
            out["quat"] = q
            out["rpy"] = quat_to_rpy(*q) if any(q) else (0.0, 0.0, 0.0)
            out["config"] = cfg
            st = int(t.get("imu__status__bits", 0) or 0)
            out["no_data"] = bool(st & IMU_STATUS_BITS["IMU_NO_DATA"]); out["dropped"] = bool(st & IMU_STATUS_BITS["IMU_PACKET_DROPPED"])
            out["packets"] = (int(t.get("imu__packets_sent__x", 0) or 0), int(t.get("imu__packets_dropped__x", 0) or 0), int(t.get("imu__rx_errors__x", 0) or 0))
            out["timestamp_ns"] = int(t.get("imu__timestamp__ns", 0) or 0)
            s1 = int(t.get("diag__status_1__x", 0) or 0)
            out["faults"] = [name for name, bit in STATUS1_BITS.items() if s1 & bit]
            out["ok"] = bool(t) and not out["no_data"] and cfg != 0
        else:
            out["accel"] = [float(t.get("imu__accel_%s__mps2" % a, 0.0) or 0.0) for a in "xyz"]
            out["gyro"] = [float(t.get("imu__gyro_%s__radps" % a, 0.0) or 0.0) for a in "xyz"]
            out["temperature"] = float(t.get("imu__temperature__c", 0.0) or 0.0)
            out["quat"] = None; out["rpy"] = _rpy_from_gravity(out["accel"]); out["faults"] = []
            out["ok"] = bool(t)
        self.last = out
        return out

    # ---- calibration data on the board (parameters) and the firmware's commands (services)
    def _cmd(self, service, value, wait_s=6.0):
        """Write a command and wait for the firmware to set it back to IDLE. Blocking: call from a worker thread."""
        self.m.write_service(service, CMD[value])
        t0 = time.monotonic()
        while time.monotonic() - t0 < wait_s:
            time.sleep(0.1)
            try:
                if int(self.m.read_service(service)) == CMD["IDLE"]:
                    return True
            except Exception:
                pass
        return False

    def read_ref_frame(self) -> List[List[float]]:
        """Ask the firmware to copy the IMU's stored mounting rotation into the parameters, then read them."""
        self._cmd("imu__ref_frame__rw_cmd", "READ")
        return unflat([self.m.read_param(n) or 0.0 for n in REF_FRAME])

    def write_ref_frame(self, matrix) -> bool:
        """Write a mounting rotation to the parameters and tell the firmware to store it in the IMU and in flash."""
        if not is_rotation(matrix):
            raise ValueError("not a rotation matrix")
        for n, v in zip(REF_FRAME, flat(matrix)):
            self.m.write_param(n, float(v), commit=False)
        return self._cmd("imu__ref_frame__rw_cmd", "WRITE", wait_s=10.0)

    def verify_ref_frame(self) -> bool:
        return self._cmd("imu__ref_frame__rw_cmd", "VERIFY")

    def read_gyro_cal(self):
        self._cmd("imu__gyro_cal__rw_cmd", "READ")
        gain = unflat([self.m.read_param(n) or 0.0 for n in GYRO_GAIN]); bias = [self.m.read_param(n) or 0.0 for n in GYRO_BIAS]
        return gain, bias

    def write_gyro_cal(self, gain, bias) -> bool:
        for n, v in zip(GYRO_GAIN, flat(gain)):
            self.m.write_param(n, float(v), commit=False)
        for n, v in zip(GYRO_BIAS, bias):
            self.m.write_param(n, float(v), commit=False)
        return self._cmd("imu__gyro_cal__rw_cmd", "WRITE", wait_s=10.0)

    def identity(self) -> Dict:
        out = {}
        for key, svc in (("serial", "imu__serial_number"), ("firmware", "imu__firmware_version")):
            try:
                out[key] = self.m.read_service(svc)
            except Exception:
                out[key] = None
        return out


def _rpy_from_gravity(accel):
    ax, ay, az = accel
    if not any(accel):
        return (0.0, 0.0, 0.0)
    roll = math.degrees(math.atan2(ay, az)); pitch = math.degrees(math.atan2(-ax, math.sqrt(ay * ay + az * az)))
    return (roll, pitch, 0.0)


def find_imus(motors) -> List[Imu]:
    """Every IMU on the selected motors' boards (one per board that publishes IMU fields)."""
    out = []
    for mo in motors:
        m = mo["master"]
        try:
            names = [f.name for f in m.layout_in.fields]
        except Exception:
            continue
        kind = detect(names)
        if kind:
            mc = mo.get("cfg")
            out.append(Imu(m, kind, mc.label() if mc else "node %d" % mo.get("node", 0)))
    return out
