"""MotionRunner: turns Moves and test primitives into master commands, blocking until each
completes (or fails, or is aborted). Used by the TestEngine; the GUI's own buttons keep their
interactive generators. Everything here is headless, so it runs against the simulator."""
import math
import threading
import time
from typing import Callable, Dict, Optional, Tuple

from . import axon_defs as D
from .master import AxonMaster, Limits
from .motion import Move, NodeCal, load_nodes, save_nodes

TICK_S = 0.02


class MotionRunner:
    def __init__(self, get_master: Callable[..., Optional[AxonMaster]], make_master: Callable[[], AxonMaster], log: Callable[[str], None]):
        """get_master(node=None) returns the master that owns a node (node numbers run across every
        connected bus: node 1 is the first motor, node 2 the second, whichever NIC each is on); with
        node None it returns the active one. Each public primitive sets self.node first, so the
        helpers below address the right bus without every call site carrying it."""
        self._get_master = get_master
        self.make_master = make_master          # creates (and registers) a new AxonMaster with the chosen backend
        self.log = log
        self.nodes: Dict[int, NodeCal] = load_nodes()
        self._ff_center = 0.0
        self._ctx = threading.local()            # the node a primitive is working on, per thread (parallel tests, Home All)
        self.progress_map: Dict[int, str] = {}   # node -> one line about what the runner is doing there ("" when idle)

    @property
    def node(self) -> Optional[int]:
        return getattr(self._ctx, "node", None)

    @property
    def progress(self) -> str:
        return self.progress_map.get(self.node or 0, "") or next((p for p in self.progress_map.values() if p), "")

    @progress.setter
    def progress(self, text: str):
        self.progress_map[self.node or 0] = text

    def get_master(self, node=None):
        try:
            return self._get_master(node if node is not None else self.node)
        except TypeError:                        # a get_master that takes no argument (older callers)
            return self._get_master()

    def set_node(self, node):
        self._ctx.node = int(node) if node is not None else None

    # ---- helpers ----
    def _is_linear(self) -> bool:
        m = self.get_master()
        return bool(m is not None and getattr(m, "motor_type", "rotary") == "linear")

    def _conv(self, v_units: float) -> float:
        """Move/step units -> SI: degrees -> rad (rotary), mm -> m (linear)."""
        return v_units / 1000.0 if self._is_linear() else math.radians(v_units)

    def _unit(self) -> str:
        return "mm" if self._is_linear() else "deg"

    def _fmt(self, v_si: float) -> str:
        return "%+.2f %s" % ((v_si * 1000.0) if self._is_linear() else math.degrees(v_si), self._unit())

    def _deg(self, pos_rad: float, node: int = 1) -> str:
        """Report positions in the node's units from its center (0 = center); absolute if no center."""
        c = self.nodes.get(node)
        if self._cal_valid(node):
            return self._fmt(pos_rad - c.center_rad)
        return self._fmt(pos_rad) + " (abs)"

    def _m(self) -> AxonMaster:
        m = self.get_master()
        if m is None:
            raise RuntimeError("no master: run connect first")
        return m

    def _kick(self, m):
        m.kick()

    def _cal(self, node: int) -> NodeCal:
        return self.nodes.setdefault(node, NodeCal(node=node))

    def _unit_id(self, node=None) -> str:
        """What identifies the connected unit for calibration purposes: the simulator is its own unit,
        hardware is the slave's name (serial when the firmware publishes one)."""
        m = self.get_master(node)
        try:
            from .master import SimBackend
            if m is not None and isinstance(m.b, SimBackend):
                return "sim-%s" % m.motor_type
            return m.slaves[m.pos].name if (m is not None and m.slaves) else ""
        except Exception:
            return ""

    def _cal_valid(self, node: int) -> bool:
        """A stored calibration counts only if it was taken on the same kind of actuator and the same
        unit (the simulator never shares a calibration with hardware)."""
        c = self.nodes.get(node)
        if c is None or c.center_rad is None:
            return False
        m = self.get_master(node)
        want = "linear" if (m is not None and m.motor_type == "linear") else "rotary"
        if (c.motor_type or want) != want:
            return False
        uid = self._unit_id(node)
        if uid and c.serial and c.serial != uid:
            return False
        return True

    def _center(self, node: int) -> float:
        c = self._cal(node)
        if not self._cal_valid(node):
            want = "linear" if self._is_linear() else "rotary"
            if c.center_rad is not None and (c.motor_type or want) != want:
                raise RuntimeError("node %d's stored center is for a %s actuator; this node is %s - run find_center" % (node, c.motor_type, want))
            raise RuntimeError("node %d has no center: run find_center first" % node)
        return c.center_rad

    # ---- primitives ----
    def connect(self) -> Tuple[bool, str]:
        self.set_node(None)
        m = self.get_master(1) or self.get_master()
        if m is None or not m.slaves:
            m = self.make_master()
            m.open_and_scan()
        axons = [s for s in m.slaves if s.is_axon]
        return (len(axons) > 0), "%d slave(s), %d Axon" % (len(m.slaves), len(axons))

    def select(self, node: int) -> Tuple[bool, str]:
        self.set_node(node)
        m = self._m()
        # on one bus node k is slave k; with several buses the GUI registers each motor's (bus, slave)
        # and the master handed back for the node already carries its slave position
        if getattr(m, "multi_bus", False):
            pos = m.pos if getattr(m, "pos", None) is not None else next((s.pos for s in m.slaves if s.is_axon), 0)
        else:
            pos = node - 1
        if pos < 0 or pos >= len(m.slaves):
            return False, "node %d not on the bus" % node
        if not m.running:
            m.select(pos)
            if not m.start():
                return False, m.last_error
        cal = self._cal(node)
        cal.gear_ratio = m.gear_ratio
        if cal.center_rad is None:                     # a fresh record takes this unit's identity;
            cal.serial = self._unit_id() or m.slaves[pos].name   # a stored one keeps its own, so a mismatch is seen

        return True, "node %d in OP, gear ratio %.0f" % (node, m.gear_ratio)

    def apply_limits(self, params: Dict, node=None) -> Tuple[bool, str]:
        if node is not None: self.set_node(node)
        m = self._m()
        cur = m.limits
        vals = {k: float(params.get(k, getattr(cur, k))) for k in Limits.__dataclass_fields__}
        m.limits = Limits(**vals)
        return True, str(m.limits)

    def enable(self, node=None) -> Tuple[bool, str]:
        if node is not None: self.set_node(node)
        m = self._m()
        m.enable()
        t0 = time.monotonic()
        while time.monotonic() - t0 < 4.0:
            self._kick(m)
            if m.enable_phase == "enabled":
                # let the alignment finish if it is running
                t1 = time.monotonic()
                while "COMMUTATION_INCOMPLETE" in m.telemetry.get("info_flags", "") and time.monotonic() - t1 < 5.0:
                    self._kick(m); time.sleep(TICK_S)
                return True, "enabled at %s" % self._deg(m.enable_position or 0.0)
            if not m.enable_requested and m.enable_phase == "":
                return False, m.last_error or "enable refused"
            time.sleep(TICK_S)
        return False, "enable did not complete"

    def disable(self, node=None) -> Tuple[bool, str]:
        if node is not None: self.set_node(node)
        m = self._m()
        m.targets.mode = D.MODES["OFF"]
        m.disable()
        return True, "disabled"

    def deenergize(self, params: Dict, node=None) -> Tuple[bool, str]:
        if node is not None: self.set_node(node)
        """Disable the drive (voltage off, mode OFF) and wait for the firmware to report MOTOR_DISABLED.
        Passes only on confirmation, so a test that ends with this step is known to have left the
        motor de-energized."""
        m = self._m()
        m.sweep_active = False
        m.targets.mode = D.MODES["OFF"]
        m.disable()
        timeout = float(params.get("timeout_s", 3.0))
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout:
            self._kick(m)
            if m.motor_confirmed_off():
                return True, "motor de-energized (%s confirmed in %.2f s)" % ("mode OFF" if m.ctrl_profile == "sdo_mode" else "MOTOR_DISABLED", time.monotonic() - t0)
            time.sleep(TICK_S)
        return False, "disable sent but the firmware did not confirm within %.0f s" % timeout

    def hold(self, kp=None, kd=None, node=None) -> Tuple[bool, str]:
        if node is not None: self.set_node(node)
        m = self._m()
        p = m.position() or 0.0
        m.set_mode(D.MODES["ACTUATOR_IMPEDANCE"])
        dkp, dkd = (20000.0, 300.0) if self._is_linear() else (150.0, 1.25)
        m.set_targets(position_rad=p, velocity_radps=0.0, effort_nm=0.0,
                      kp=float(kp if kp is not None else m.targets.kp or dkp), kd=float(kd if kd is not None else m.targets.kd or dkd))
        return True, "holding at %s" % self._deg(p)

    def halt(self, node=None) -> Tuple[bool, str]:
        if node is not None: self.set_node(node)
        m = self._m()
        m.sweep_active = False
        return self.hold()

    def _drive_lost(self, m) -> Optional[str]:
        """Reason the move cannot continue, or None: link lost, stopping fault, drive disabled."""
        if m.link_lost_at is not None:
            return "link lost"
        if m.telemetry.get("fault_flags"):
            return "fault: " + m.telemetry["fault_flags"]
        if not (m.status_word & D.SW_OPERATION_ENABLED):
            return "drive disabled" + ((": " + m.stop_reason) if getattr(m, "stop_reason", "") else "")
        return None

    # ---- feed-forward ----
    def _ff(self, mv: Move, pos_rad: float, center_rad: float) -> float:
        """Constant + gravity feed-forward at this position (N m at the output)."""
        ang = mv.from_rad(pos_rad - center_rad) if mv.motor_type == "rotary" else 0.0
        return mv.ff_torque_nm + mv.gravity_nm * math.sin(math.radians(ang - mv.gravity_zero_deg))

    # ---- moves ----
    def run_move(self, mv: Move, abort: threading.Event) -> Tuple[bool, str]:
        self.set_node(mv.node)
        m = self._m()
        if not (m.status_word & D.SW_OPERATION_ENABLED):
            return False, "drive is not enabled"
        errs = mv.validate()
        if errs:
            return False, "; ".join(errs)
        want = "linear" if self._is_linear() else "rotary"
        if mv.motor_type != want:
            return False, "move %s is for a %s actuator; node %d is %s" % (mv.move_id, mv.motor_type, mv.node, want)
        if mv.kind == "dwell":
            return self._dwell(mv.duration_s, abort)
        if mv.kind == "find_center":
            # the move's speed is the slow approach speed near a known stop; fast travel is always 45 deg/s
            return self.find_center(mv.node, {"fast": 50.0, "slow": min(mv.speed, 50.0)}, abort, mv)
        m.set_mode(D.MODES["ACTUATOR_IMPEDANCE"])
        m.set_targets(kp=mv.kp, kd=mv.kd, effort_nm=0.0, velocity_radps=0.0)
        p0 = m.position() or 0.0
        if mv.kind == "hold":
            m.set_targets(position_rad=p0, effort_nm=self._ff(mv, p0, center))
            return True, "holding at %s" % self._deg(p0, mv.node)
        # limits in rad, absolute, from the node's center
        try:
            center = self._center(mv.node) if mv.kind in ("ramp", "sweep") else (self._cal(mv.node).center_rad if self._cal_valid(mv.node) else p0)
        except RuntimeError as e:
            return False, "%s (a %s move is defined from the center)" % (e, mv.kind)
        self._ff_center = center
        lo, hi = center - mv.to_rad(mv.minus_limit), center + mv.to_rad(mv.plus_limit)
        if mv.kind == "step":
            goal = min(hi, max(lo, p0 + mv.to_rad(mv.amplitude)))
            m.set_targets(position_rad=goal, effort_nm=self._ff(mv, goal, center))
            return self._complete(mv, goal, abort)
        if mv.kind == "ramp":
            goal = min(hi, max(lo, center + mv.to_rad(mv.target)))
            return self._profile(mv, p0, goal, abort)
        if mv.kind == "sine":
            A, w = mv.to_rad(mv.amplitude), 2 * math.pi / max(mv.period_s, 0.05)
            t0 = time.monotonic()
            dur = mv.timeout_s
            while time.monotonic() - t0 < dur and not abort.is_set():
                el = time.monotonic() - t0
                pt = min(hi, max(lo, p0 + A * math.sin(w * el)))
                m.set_targets(position_rad=pt, velocity_radps=A * w * math.cos(w * el), effort_nm=self._ff(mv, pt, center))
                self._kick(m)
                lost = self._drive_lost(m)
                if lost:
                    return False, lost
                time.sleep(TICK_S)
            m.set_targets(position_rad=m.position() or p0, velocity_radps=0.0)
            return (not abort.is_set()), ("sine ran %.1f s" % (time.monotonic() - t0))
        if mv.kind == "sweep":
            return self._sweep(mv, lo, hi, abort)
        return False, "unsupported kind %s" % mv.kind

    def run_coupled_move(self, mv: Move, nodes, skew_si: float, abort: threading.Event) -> Tuple[bool, str]:
        """A move on a coupled group: the leader (mv.node) runs the move; a mirror thread copies the
        leader's targets, relative to each motor's start, onto the followers every 5 ms, so the
        members track within a cycle or two of each other. The guard disables every member and
        fails the move if any two drift apart by more than skew_si (SI) from their starting
        difference, if a member leaves operation-enabled, or if a link is lost."""
        nodes = [int(n) for n in nodes]
        if mv.node not in nodes:
            nodes = [mv.node] + nodes
        masters = [(n, self.get_master(n)) for n in nodes]
        if any(m is None or not m.running for _, m in masters):
            return False, "a coupled motor is not running"
        if any(not (m.status_word & D.SW_OPERATION_ENABLED) for _, m in masters):
            return False, "a coupled motor is not enabled: %s" % ", ".join("node %d" % n for n, m in masters if not (m.status_word & D.SW_OPERATION_ENABLED))
        lead = masters[0][1]
        base = {n: (m.position() or 0.0) for n, m in masters}
        breach = {"why": ""}
        stop = threading.Event()

        def mirror():
            while not stop.is_set():
                t = lead.targets
                lp = lead.position()
                for n, m in masters[1:]:
                    m.set_targets(position_rad=t.position_rad - base[lead_node] + base[n], velocity_radps=t.velocity_radps,
                                  kp=t.kp, kd=t.kd, effort_nm=t.effort_nm)
                    self._kick(m)                                   # the followers' deadmen are fed here
                # the guard
                for n, m in masters:
                    if not (m.status_word & D.SW_OPERATION_ENABLED) or m.link_lost_at is not None:
                        breach["why"] = "node %d %s" % (n, "link lost" if m.link_lost_at is not None else "left operation-enabled: faults [%s]" % m.telemetry.get("fault_flags", ""))
                        break
                if not breach["why"] and lp is not None:
                    for n, m in masters[1:]:
                        p = m.position()
                        if p is None:
                            continue
                        d = (p - base[n]) - (lp - base[lead_node])
                        if abs(d) > skew_si:
                            breach["why"] = "skew %s between node %d and node %d exceeds the coupling limit %s" % (self._fmt(abs(d)).lstrip("+"), lead_node, n, self._fmt(skew_si).lstrip("+"))
                            break
                if breach["why"]:
                    for n, m in masters:
                        try:
                            m.targets.mode = D.MODES["OFF"]; m.disable()
                        except Exception:
                            pass
                    self.log("coupled move %s: %s - every member disabled" % (mv.move_id, breach["why"]))
                    abort.set(); stop.set(); return
                time.sleep(0.005)
        lead_node = masters[0][0]
        for n, m in masters[1:]:
            m.set_mode(D.MODES["ACTUATOR_IMPEDANCE"])
            m.set_targets(kp=mv.kp, kd=mv.kd, effort_nm=0.0, velocity_radps=0.0, position_rad=base[n])
        th = threading.Thread(target=mirror, daemon=True); th.start()
        try:
            ok, detail = self.run_move(mv, abort)
        finally:
            stop.set(); th.join(1.0)
        if breach["why"]:
            return False, breach["why"]
        return ok, "coupled %s: %s" % (", ".join("node %d" % n for n in nodes), detail)

    def dwell(self, s, abort):
        return self._dwell(s, abort)

    def _dwell(self, s, abort):
        t0 = time.monotonic()
        m = self.get_master()
        while time.monotonic() - t0 < s and not abort.is_set():
            if m:
                self._kick(m)
            time.sleep(TICK_S)
        return (not abort.is_set()), "dwelt %.1f s" % s

    def _complete(self, mv: Move, goal: float, abort: threading.Event) -> Tuple[bool, str]:
        """Timed completion: within tolerance before the timeout; continuous: hold for timeout_s."""
        m = self._m()
        tol = mv.to_rad(mv.tolerance)
        t0 = time.monotonic()
        while time.monotonic() - t0 < mv.timeout_s:
            if abort.is_set():
                return False, "aborted"
            lost = self._drive_lost(m)
            if lost:
                return False, lost
            p = m.position() or 0.0
            if mv.completion == "timed" and abs(p - goal) <= tol:
                return True, "reached %s (goal %s) in %.1f s" % (self._deg(p, mv.node), self._deg(goal, mv.node), time.monotonic() - t0)
            self._kick(m); time.sleep(TICK_S)
        if mv.completion == "continuous":
            return True, "held %.1f s" % mv.timeout_s
        p = m.position() or 0.0
        return False, "did not reach %s in %.1f s (at %s, error %s, tolerance %.2f %s)" % (
            self._deg(goal, mv.node), mv.timeout_s, self._deg(p, mv.node), self._fmt(abs(p - goal)).lstrip("+"), mv.tolerance, mv.units)

    def _profile(self, mv: Move, p0: float, goal: float, abort: threading.Event) -> Tuple[bool, str]:
        """Trapezoidal target ramp at mv.speed with mv.accel, then timed completion at the goal."""
        m = self._m()
        v, a = mv.to_rad(mv.speed), max(mv.to_rad(mv.accel), 1e-6)
        dist = goal - p0
        sgn = 1.0 if dist >= 0 else -1.0
        t0 = time.monotonic()
        cur_v, pos = 0.0, p0
        last = t0
        while abs(pos - goal) > 1e-4 and not abort.is_set():
            now = time.monotonic(); dt = now - last; last = now
            remaining = abs(goal - pos)
            v_allowed = max(min(v, math.sqrt(2 * a * remaining)), 0.02 * v)   # decelerate into the goal, never below a crawl
            cur_v = min(v_allowed, cur_v + a * dt)
            pos += sgn * cur_v * dt
            if (sgn > 0 and pos > goal) or (sgn < 0 and pos < goal):
                pos = goal
            m.set_targets(position_rad=pos, velocity_radps=sgn * cur_v, effort_nm=self._ff(mv, pos, self._ff_center))
            self._kick(m)
            lost = self._drive_lost(m)
            if lost:
                return False, lost
            if time.monotonic() - t0 > mv.timeout_s:
                break
            time.sleep(TICK_S)
        m.set_targets(position_rad=goal, velocity_radps=0.0)
        return self._complete(mv, goal, abort)

    def _sweep(self, mv: Move, lo: float, hi: float, abort: threading.Event) -> Tuple[bool, str]:
        m = self._m()
        v = mv.to_rad(mv.speed)
        dur = mv.timeout_s           # a continuous move runs for timeout_s inside a test, then holds
        t0 = time.monotonic()
        sgn = 1.0
        pos = m.position() or lo
        last = t0
        legs = 0
        while time.monotonic() - t0 < dur and not abort.is_set():
            now = time.monotonic(); dt = now - last; last = now
            pos += sgn * v * dt
            if pos >= hi:
                pos, sgn, legs = hi, -1.0, legs + 1
            elif pos <= lo:
                pos, sgn, legs = lo, 1.0, legs + 1
            m.set_targets(position_rad=pos, velocity_radps=sgn * v, effort_nm=self._ff(mv, pos, self._ff_center))
            self._kick(m)
            lost = self._drive_lost(m)
            if lost:
                return False, lost
            time.sleep(TICK_S)
        m.set_targets(position_rad=m.position() or pos, velocity_radps=0.0)
        return (not abort.is_set()), "swept %d leg(s) in %.1f s" % (legs, time.monotonic() - t0)

    def home(self, node: int, params: Dict, abort: threading.Event) -> Tuple[bool, str]:
        self.set_node(node)
        """Ramp to the node's center (0 deg) with acceleration and deceleration, settle within
        `tolerance` deg (default 1.0) inside `timeout_s` (default 20), and hold there."""
        m = self._m()
        if not (m.status_word & D.SW_OPERATION_ENABLED):
            return False, "drive is not enabled"
        center = self._center(node)
        v = min(self._conv(float(params.get("speed", 45.0))), 0.9 * m.limits.max_velocity_radps)
        accel = self._conv(float(params.get("accel", 120.0)))
        tol = self._conv(float(params.get("tolerance", 1.0)))
        timeout = float(params.get("timeout_s", 20.0))
        dkp, dkd = (20000.0, 300.0) if self._is_linear() else (150.0, 1.25)
        m.set_mode(D.MODES["ACTUATOR_IMPEDANCE"])
        m.set_targets(kp=float(params.get("kp", dkp)), kd=float(params.get("kd", dkd)), effort_nm=0.0)
        pos = m.position() or center
        sgn = 1.0 if center >= pos else -1.0
        t0 = time.monotonic(); last = t0; vc = 0.0
        while (sgn > 0 and pos < center) or (sgn < 0 and pos > center):
            if abort.is_set():
                return False, "aborted"
            now = time.monotonic(); dt = now - last; last = now
            remaining = abs(center - pos)
            vc = min(v, vc + accel * dt, max(math.sqrt(2 * accel * remaining), 0.05 * v))
            pos += sgn * vc * dt
            if (sgn > 0 and pos > center) or (sgn < 0 and pos < center):
                pos = center
            m.set_targets(position_rad=pos, velocity_radps=sgn * vc)
            self._kick(m)
            self.progress = "Go Home: ramping to the center at %s/s, position %s, %s to go" % (self._fmt(vc).lstrip("+"), self._fmt(m.position() or pos), self._fmt(abs(center - pos)).lstrip("+"))
            lost = self._drive_lost(m)
            if lost:
                self.progress = ""
                return False, lost
            if time.monotonic() - t0 > timeout:
                break
            if abort.is_set():
                return False, "aborted"
            time.sleep(TICK_S)
        m.set_targets(position_rad=center, velocity_radps=0.0)
        self.progress = "Go Home: at the center, settling"
        while time.monotonic() - t0 < timeout:
            if abort.is_set():
                return False, "aborted"
            lost = self._drive_lost(m)
            if lost:
                return False, lost
            p = m.position() or 0.0
            if abs(p - center) <= tol:
                return True, "at center (%s) in %.1f s, holding" % (self._deg(p, node), time.monotonic() - t0)
            self._kick(m); time.sleep(TICK_S)
        p = m.position() or 0.0
        m.set_targets(position_rad=p, velocity_radps=0.0)
        m.disable()
        self.log("home: did not reach center in %.0f s - drive disabled" % timeout)
        return False, "did not reach center in %.0f s (at %s) - drive disabled" % (timeout, self._deg(p, node))

    def find_center(self, node: int, params: Dict, abort: threading.Event, mv: Optional[Move] = None) -> Tuple[bool, str]:
        self.set_node(node)
        """Find both end stops by stall and store the midpoint as the node's center.
        Fast: travels at `fast` deg/s (default 45, capped by the velocity clamp) with an acceleration
        ramp, slowing to `slow` deg/s (default 12; a `speed` param is taken as `slow`) inside
        `slow_zone` deg (default 10) of a stop known from a previous calibration. Without a previous calibration the whole search runs at the fast
        speed; the stall detector and the spring clamp keep the touch gentle either way. Then returns
        to the center at the fast speed and dwells 2 s. About 12 s for 200 deg of travel."""
        m = self._m()
        if not (m.status_word & D.SW_OPERATION_ENABLED):
            return False, "drive is not enabled"
        conv = self._conv
        # "speed" (from older steps and from a move file) is the SLOW approach speed; fast travel is 45 deg/s unless "fast" is given
        cap = 0.9 * m.limits.max_velocity_radps
        want_fast = conv(float(params.get("fast", 50.0)))
        want_center = conv(float(params.get("center", 1.5 * float(params.get("fast", 50.0)))))
        v_fast = min(want_fast, cap)
        v_slow = min(conv(float(params.get("slow", params.get("speed", 12.0)))), v_fast)
        v_center = min(want_center, cap)
        zone = conv(float(params.get("slow_zone", 6.0)))
        accel = conv(float(params.get("accel", 120.0)))
        if want_fast > cap or want_center > cap:
            self.log("find_center: speeds capped at %s/s by the velocity limit (%s/s) - raise it on the Limits page for a faster search" % (
                self._fmt(cap).lstrip("+"), self._fmt(m.limits.max_velocity_radps).lstrip("+")))
        dkp, dkd = (20000.0, 300.0) if self._is_linear() else (150.0, 1.25)
        if mv is not None:
            dkp, dkd = mv.kp, mv.kd
        kp, kd = float(params.get("kp", dkp)), float(params.get("kd", dkd))
        prev = self.nodes.get(node) if self._cal_valid(node) else None
        known = {+1.0: prev.stop_pos_rad, -1.0: prev.stop_neg_rad} if (prev and prev.stop_pos_rad is not None and prev.stop_neg_rad is not None) else {}
        m.set_mode(D.MODES["ACTUATOR_IMPEDANCE"])
        m.set_targets(kp=kp, kd=kd, effort_nm=0.0)
        m.sweep_active = True
        stops = {}
        t_all = time.monotonic()
        total_timeout = float(params.get("timeout_s", 30.0 if self._is_linear() else 60.0))   # for the whole search
        def fail(msg):
            m.sweep_active = False
            m.set_targets(position_rad=m.position() or 0.0, velocity_radps=0.0)
            m.disable()
            self.log("find_center: %s - drive disabled" % msg)
            return False, msg + " (drive disabled)"
        try:
            for sgn in (+1.0, -1.0):
                pos = m.position() or 0.0
                start_pos = pos
                m._stall_since, m.stalled = None, False
                t0 = time.monotonic(); last = t0; v = 0.0
                while not abort.is_set():
                    now = time.monotonic(); dt = now - last; last = now
                    # speed: slow inside the zone of a known stop, fast elsewhere; accelerate smoothly
                    v_cmd = v_fast
                    if sgn in known and abs(known[sgn] - pos) < zone:
                        v_cmd = v_slow
                    v = min(v_cmd, v + accel * dt) if v_cmd >= v else v_cmd
                    pos += sgn * v * dt
                    m.set_targets(position_rad=pos, velocity_radps=sgn * v)
                    self._kick(m)
                    self.progress = "Find Home: seeking the %s stop at %s/s (%s), position %s, %.1f s%s" % (
                        "+" if sgn > 0 else "-", self._fmt(v).lstrip("+"), "slow" if v_cmd == v_slow else "fast", self._fmt(m.position() or pos), time.monotonic() - t0,
                        ("   (- stop found at %s)" % self._fmt(stops[1.0])) if sgn < 0 else "")
                    if m.stalled:
                        stops[sgn] = m.position() or pos
                        self.log("find_center: stop at %s (abs) going %s, %.1f s" % (self._fmt(stops[sgn]), "+" if sgn > 0 else "-", time.monotonic() - t0))
                        break
                    lost = self._drive_lost(m)
                    if lost:
                        return fail("%s while finding the %s stop" % (lost, "+" if sgn > 0 else "-"))
                    if time.monotonic() - t_all > total_timeout:
                        return fail("no stop found going %s within %.0f s" % ("+" if sgn > 0 else "-", total_timeout))
                    sp = getattr(m, "spec", None)
                    if sp is not None and abs((m.position() or pos) - start_pos) > (sp.travel_abs or sp.travel) * 1.1:
                        return fail("travelled %s going %s without a stop - more than the %s specification allows (%s); stall detection or the specification is wrong" % (
                            self._fmt(abs((m.position() or pos) - start_pos)).lstrip("+"), "+" if sgn > 0 else "-", sp.part, self._fmt(sp.travel_abs or sp.travel).lstrip("+")))
                    time.sleep(TICK_S)
                if abort.is_set():
                    return fail("aborted")
                self.progress = "Find Home: %s stop found at %s, backing off" % ("+" if sgn > 0 else "-", self._fmt(stops[sgn]))
                m.set_targets(position_rad=stops[sgn] - sgn * self._conv(1.5 if self._is_linear() else 1.7), velocity_radps=0.0)   # back off the stop 1.5 mm / 1.7 deg
                self._dwell(0.3, abort)
        finally:
            m.sweep_active = False
            self.progress = ""
        v = v_fast
        sp = getattr(m, "spec", None)
        if sp is not None and (stops[1.0] - stops[-1.0]) > (sp.travel_abs or sp.travel) * 1.1:
            return fail("found travel %s exceeds the %s specification (%s)" % (self._fmt(stops[1.0] - stops[-1.0]).lstrip("+"), sp.part, self._fmt(sp.travel_abs or sp.travel).lstrip("+")))
        cal = self._cal(node)
        cal.serial = self._unit_id() or cal.serial
        self.progress = "Find Home: both stops found, ramping to the center %s at %s/s" % (self._fmt(0.5 * (stops[1.0] + stops[-1.0])), self._fmt(v_center).lstrip("+"))
        cal.stop_pos_rad, cal.stop_neg_rad = stops[1.0], stops[-1.0]
        cal.center_rad = 0.5 * (stops[1.0] + stops[-1.0])
        cal.gear_ratio = m.gear_ratio
        cal.motor_type = "linear" if self._is_linear() else "rotary"
        self.nodes[node] = cal
        save_nodes(self.nodes)
        # ramp to the center at the search speed, settle, dwell 2 s there
        pos = m.position() or cal.center_rad
        sgn = 1.0 if cal.center_rad >= pos else -1.0
        last = time.monotonic(); t0 = last; vc = 0.0
        while (sgn > 0 and pos < cal.center_rad) or (sgn < 0 and pos > cal.center_rad):
            if abort.is_set():
                return fail("aborted on the way to center")
            if time.monotonic() - t_all > total_timeout + 20.0:
                return fail("did not reach the center within the time allowed")
            now = time.monotonic(); dt = now - last; last = now
            remaining = abs(cal.center_rad - pos)
            vc = min(v_center, vc + 1.5 * accel * dt, max(math.sqrt(2 * accel * remaining), 0.05 * v_center))   # decelerate into the center
            pos += sgn * vc * dt
            pos = cal.center_rad if (sgn > 0 and pos > cal.center_rad) or (sgn < 0 and pos < cal.center_rad) else pos
            m.set_targets(position_rad=pos, velocity_radps=sgn * vc)
            self._kick(m); time.sleep(TICK_S)
        m.set_targets(position_rad=cal.center_rad, velocity_radps=0.0)
        self.progress = "Find Home: at the center, dwelling 2 s"
        self._dwell(2.0, abort)
        self.progress = ""
        here = m.position() or cal.center_rad
        return True, "stops %s / %s from center, travel %s; at center (%s) and dwelt 2 s; %.1f s total" % (
            self._fmt(cal.stop_neg_rad - cal.center_rad), self._fmt(cal.stop_pos_rad - cal.center_rad), self._fmt(cal.travel_rad).lstrip("+"), self._fmt(here - cal.center_rad), time.monotonic() - t_all)
