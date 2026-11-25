"""Track files (0.8.85): the Monitor's Save track writes the IMU's position track - and, under --sim, the simulator's true path - in
one of the formats people exchange trajectories and point clouds in. Standard library only.

Which format, and why these four:

- csv - the plain one: a header row, then one sample per line with the time, the estimate, its velocity, the attitude and (when there
  is one) the true position. Opens in a spreadsheet, pandas, MATLAB, anything. The default: for sharing a track this is what people
  expect.

Time (0.8.86): every point carries three stamps - t_s, seconds since the first point of the file; t_mono_s, the host's monotonic clock,
the one clock every AxonDrive recording uses (the motors' _monitor_<motor>.csv and the IMU's CSV carry the same column, so the files of
one run line up to the sample); and t_epoch_s, the wall clock in Unix seconds (UTC), for files from different computers or days. The
stamps are the host's receive time of each IMU sample (the VN-100 streams at up to 400 Hz over USB; the receive jitter is about a
millisecond), 0.1 ms resolution. TUM files use the wall clock, as that format expects.
- tum - the trajectory format of the TUM RGB-D benchmark, "t x y z qx qy qz qw" per line in meters, which the trajectory-evaluation
  tools (evo, rpg_trajectory_evaluation) and most SLAM / VIO work read. The choice when the track is to be compared against another
  trajectory (the simulator's true path goes to a second file, <name>_truth.txt, so evo can evaluate one against the other).
- ply - the Stanford polygon format as an ASCII point cloud: x y z plus t and kind (0 estimate, 1 truth) as per-point properties; it
  opens in CloudCompare, MeshLab, Open3D, Blender. The choice when the track is to be looked at as a 3-D shape.
- pcd - the Point Cloud Library's format (ASCII), the same fields; the choice in a ROS / PCL toolchain.

Point-cloud formats carry no order or time on their own (the t property does), so a trajectory is usually exchanged as csv or tum
and a cloud as ply or pcd; the Settings page's Track file format chooses (appsettings "track_format"). All in the robot frame
(X right, Y up, Z out of the back of the torso - right-handed); csv, ply and pcd in millimeters, tum in meters as its tools expect."""
import math
import time
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

FORMATS = {
    "csv": {"ext": "csv", "label": "CSV (t, t_mono, t_epoch, x, y, z, vx, vy, vz, attitude, true x y z; mm)"},
    "tum": {"ext": "txt", "label": "TUM trajectory (t_epoch x y z qx qy qz qw; m)"},
    "ply": {"ext": "ply", "label": "PLY point cloud (x y z t t_epoch kind; mm)"},
    "pcd": {"ext": "pcd", "label": "PCD point cloud (x y z t t_epoch kind; mm)"},
}
DEFAULT = "csv"


def _robot_mm(p, origin):
    from .kinematics import track_to_robot
    return [1000.0 * v for v in track_to_robot([p[i] + origin[i] for i in range(3)])]


def _quat(roll_deg, pitch_deg, yaw_deg):
    """x, y, z, w of the attitude (the IMU's roll, pitch, yaw) - the TUM convention."""
    r, p, y = (math.radians(v) / 2.0 for v in (roll_deg, pitch_deg, yaw_deg))
    cr, sr, cp, sp, cy, sy = math.cos(r), math.sin(r), math.cos(p), math.sin(p), math.cos(y), math.sin(y)
    return (sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy)


def save(path: str, fmt: str, rows: Sequence[Tuple], truth: Sequence[Tuple[float, Tuple[float, float, float]]], origin=(0.0, 0.0, 0.0), meta: Optional[Dict] = None) -> int:
    """Write the track. rows: (t, x, y, z, roll, pitch, yaw[, vx, vy, vz]) per sample, tracker frame, m, deg, m/s, t the host's
    monotonic clock; truth: (t, (x, y, z)) in the same frame; origin: added to every position (the track's zero in the tracker frame, m:
    the mount, or 0 with Re-zero at home); meta: strings for the header. Returns the number of estimate points written."""
    from .analysis import epoch_of
    fmt = fmt if fmt in FORMATS else DEFAULT
    meta = dict(meta or {})
    t0 = rows[0][0] if rows else (truth[0][0] if truth else 0.0)
    off = epoch_of(0.0)
    est = []
    for r in rows:
        t, x, y, z, rl, pt, yw = r[:7]
        v = r[7:10] if len(r) >= 10 else (float("nan"),) * 3
        est.append((t, _robot_mm((x, y, z), origin), (rl, pt, yw), _robot_mm(v, (0.0, 0.0, 0.0))))
    tru = [(t, _robot_mm(p, origin)) for t, p in truth]
    head = ["AxonDrive track" + ((" " + str(meta["axondrive"])) if meta.get("axondrive") else ""), "frame: " + str(meta.get("frame", "robot: X right, Y up, Z out of the back of the torso; mm"))]
    for k in ("system", "imu", "mode", "lever_mm", "origin"):
        if k in meta:
            head.append("%s: %s" % (k, meta[k]))
    head.append("time: t_s since the first point; t_mono_s the host's monotonic clock (the motors' CSVs carry it too); t_epoch_s Unix seconds UTC; first point at %s UTC"
                % time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(t0 + off)))
    if fmt == "csv":
        with open(path, "w") as f:
            for line in head:
                f.write("# %s\n" % line)
            f.write("t_s,t_mono_s,t_epoch_s,x_mm,y_mm,z_mm,vx_mmps,vy_mmps,vz_mmps,roll_deg,pitch_deg,yaw_deg,true_x_mm,true_y_mm,true_z_mm\n")
            j = 0
            for t, p, a, v in est:
                while j + 1 < len(tru) and tru[j + 1][0] <= t:                    # both are in time order: walk the truth along the estimate
                    j += 1
                q = None
                if tru:
                    k = j + 1 if j + 1 < len(tru) and abs(tru[j + 1][0] - t) < abs(tru[j][0] - t) else j
                    if abs(tru[k][0] - t) <= 0.02:
                        q = tru[k][1]
                vv = ("%.3f,%.3f,%.3f" % tuple(v)) if v[0] == v[0] else ",,"
                f.write("%.4f,%.4f,%.4f,%.3f,%.3f,%.3f,%s,%.3f,%.3f,%.3f,%s\n" % (t - t0, t, t + off, p[0], p[1], p[2], vv, a[0], a[1], a[2], ("%.3f,%.3f,%.3f" % tuple(q)) if q else ",,"))
        return len(est)
    if fmt == "tum":
        with open(path, "w") as f:
            for line in head:
                f.write("# %s\n" % line)
            f.write("# t x y z qx qy qz qw (t: Unix seconds; m; the IMU's attitude as the quaternion)\n")
            for t, p, a, _ in est:
                qx, qy, qz, qw = _quat(*a)
                f.write("%.4f %.6f %.6f %.6f %.6f %.6f %.6f %.6f\n" % (t + off, p[0] / 1000.0, p[1] / 1000.0, p[2] / 1000.0, qx, qy, qz, qw))
        if tru:
            base = path[:-4] if path.lower().endswith(".txt") else path
            with open(base + "_truth.txt", "w") as f:
                f.write("# the simulator's true path: t x y z qx qy qz qw (t: Unix seconds; m; attitude not recorded: identity)\n")
                for t, p in tru:
                    f.write("%.4f %.6f %.6f %.6f 0 0 0 1\n" % (t + off, p[0] / 1000.0, p[1] / 1000.0, p[2] / 1000.0))
        return len(est)
    pts = [(p, t, 0) for t, p, _, _ in est] + [(p, t, 1) for t, p in tru]
    if fmt == "ply":
        with open(path, "w") as f:
            f.write("ply\nformat ascii 1.0\n")
            for line in head:
                f.write("comment %s\n" % line)
            f.write("comment kind: 0 = the IMU's position estimate, 1 = the simulator's true path\n")
            f.write("element vertex %d\nproperty float x\nproperty float y\nproperty float z\nproperty float t\nproperty double t_epoch\nproperty uchar kind\nend_header\n" % len(pts))
            for p, t, k in pts:
                f.write("%.3f %.3f %.3f %.4f %.4f %d\n" % (p[0], p[1], p[2], t - t0, t + off, k))
        return len(est)
    with open(path, "w") as f:                                                      # pcd
        f.write("# .PCD v0.7 - Point Cloud Data file format\n")
        for line in head:
            f.write("# %s\n" % line)
        f.write("VERSION 0.7\nFIELDS x y z t t_epoch kind\nSIZE 4 4 4 4 8 1\nTYPE F F F F F U\nCOUNT 1 1 1 1 1 1\nWIDTH %d\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\nPOINTS %d\nDATA ascii\n" % (len(pts), len(pts)))
        for p, t, k in pts:
            f.write("%.3f %.3f %.3f %.4f %.4f %d\n" % (p[0], p[1], p[2], t - t0, t + off, k))
    return len(est)
