"""System configuration: the motors AxonDrive found, their ids and names, and per-motor settings.

Motor ids are assigned at discovery, in bus order: ML_### for a linear actuator, MR_### for a rotary,
with ### counting up across both types (three motors are 001, 002, 003 whatever their types). The
id is also the default name. A file in systems/ keeps, per motor: the name, the Limits page values (SI)
and the Move page settings for each move kind (in the move file's units: degrees for rotary, mm for
linear). Nothing is loaded by itself: the application starts from the discovery every time, and a file is
loaded only when the user picks it, and accepted only when its motors match what was found, in
order, type for type; otherwise the discovery ids and defaults stand. templates/systemcfg.json is
the blank template (an empty motor list) and is read-only."""
import os
import json
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional

SYSCFG_DIR = "systems"                      # the configurations the user saves, under their own names
SYSCFG_TEMPLATE = os.path.join("templates", "systemcfg.json")   # the blank, read-only template; never written
MOVE_SETTING_KEYS = ("plus_limit", "minus_limit", "target", "amplitude", "speed", "accel", "period_s", "kp", "kd",
                     "completion", "timeout_s", "tolerance", "ff_torque_nm", "gravity_nm", "gravity_zero_deg")


HOME_DEFAULTS = {"rotary": {"fast": 30.0, "slow": 10.0, "slow_zone": 8.0, "center": 45.0},     # deg/s, deg
                 "linear": {"fast": 40.0, "slow": 8.0, "slow_zone": 4.0, "center": 50.0}}      # mm/s, mm


def home_params(motor_type: str, stored: Optional[Dict] = None) -> Dict[str, float]:
    out = dict(HOME_DEFAULTS.get(motor_type, HOME_DEFAULTS["rotary"]))
    for k, v in (stored or {}).items():
        if k in out:
            try:
                out[k] = float(v)
            except (TypeError, ValueError):
                pass
    return out


def motor_id(n: int, motor_type: str) -> str:
    return "%s_%03d" % ("ML" if motor_type == "linear" else "MR", n)


@dataclass
class MotorCfg:
    id: str                                   # ML_001 / MR_002 ... from discovery
    type: str                                 # "linear" | "rotary"
    part: str = ""                            # PB320 / RB430 from the specification
    name: str = ""                            # user label; defaults to the id
    limits: Dict[str, float] = field(default_factory=dict)        # Limits page, SI
    moves: Dict[str, Dict] = field(default_factory=dict)          # per move kind: Move page settings, file units
    home: Dict[str, float] = field(default_factory=dict)          # Find Home speeds: fast, slow, slow_zone, center (deg/s or mm/s)
    travel: Dict[str, float] = field(default_factory=dict)        # override of the specification stroke for this unit: working, absolute (deg or mm)

    def label(self) -> str:
        return self.name or self.id


@dataclass
class SystemConfig:
    motors: List[MotorCfg] = field(default_factory=list)
    path: str = ""                            # set when saved or loaded; "" = unsaved discovery defaults
    dirty: bool = False

    # ---- discovery ----
    @classmethod
    def from_discovery(cls, found) -> "SystemConfig":
        """found: iterable of (motor_type, part) in discovery (bus) order."""
        cfg = cls()
        for i, (mt, part) in enumerate(found, start=1):
            mid = motor_id(i, mt)
            cfg.motors.append(MotorCfg(id=mid, type=mt, part=part or "", name=mid))
        return cfg

    def mismatch(self, found) -> Optional[str]:
        """None when this configuration describes exactly the motors found (count, order, type);
        otherwise a sentence saying what differs."""
        found = list(found)
        if len(found) != len(self.motors):
            return "the configuration has %d motor(s), the discovery found %d" % (len(self.motors), len(found))
        for i, ((mt, part), mc) in enumerate(zip(found, self.motors), start=1):
            if mt != mc.type:
                return "motor %d is a %s in the configuration but a %s was found" % (i, mc.type, mt)
            if mc.part and part and mc.part != part:
                return "motor %d is a %s in the configuration but a %s was found" % (i, mc.part, part)
        return None

    # ---- file ----
    def save(self, path: Optional[str] = None):
        p = path or self.path
        if not p:
            raise ValueError("no file name for the system configuration")
        if os.path.abspath(p) == os.path.abspath(SYSCFG_TEMPLATE):
            raise ValueError("%s is the read-only template; save under a name in %s" % (SYSCFG_TEMPLATE, SYSCFG_DIR))
        d = os.path.dirname(p)
        if d:
            os.makedirs(d, exist_ok=True)
        data = {"version": 1, "motors": [asdict(m) for m in self.motors]}
        tmp = p + ".tmp"
        with open(tmp, "w") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, p)
        self.path = p
        self.dirty = False

    @classmethod
    def load(cls, path: str) -> "SystemConfig":
        with open(path) as f:
            data = json.load(f)
        cfg = cls(path=path)
        for m in data.get("motors", []):
            cfg.motors.append(MotorCfg(id=m.get("id", ""), type=m.get("type", "rotary"), part=m.get("part", ""),
                                       name=m.get("name", "") or m.get("id", ""), limits=dict(m.get("limits", {})),
                                       moves={k: dict(v) for k, v in m.get("moves", {}).items()}, home=dict(m.get("home", {})), travel=dict(m.get("travel", {}))))
        return cfg

    def adopt(self, other: "SystemConfig"):
        """Take names and settings from a matching file over this discovery (ids stay from discovery)."""
        for mine, theirs in zip(self.motors, other.motors):
            mine.name = theirs.name or mine.id
            mine.limits = dict(theirs.limits)
            mine.moves = {k: dict(v) for k, v in theirs.moves.items()}
            mine.home = dict(theirs.home)
            mine.travel = dict(theirs.travel)
        self.path = other.path
        self.dirty = False

    @staticmethod
    def write_template(path: str = SYSCFG_TEMPLATE):
        """The blank template: a version and an empty motor list, read-only."""
        d = os.path.dirname(path)
        if d:
            os.makedirs(d, exist_ok=True)
        with open(path, "w") as f:
            json.dump({"version": 1, "note": "blank AxonDrive system configuration template - do not edit; saved configurations go in systems/", "motors": []}, f, indent=2)
        os.chmod(path, 0o444)

    # ---- access ----
    def motor(self, i: int) -> Optional[MotorCfg]:
        return self.motors[i] if 0 <= i < len(self.motors) else None

    def labels(self) -> List[str]:
        return [m.label() for m in self.motors]
