"""Plain names, categories and units for the telemetry signals, and the drive kinds each applies to.

The firmware's field names (actuator__effort__fxp_nm, cmd:gain__actuator_impedance_kp__fxp_nmprad, slow:bus_voltage__fxp_v, ...) are kept as
the keys of the history and the CSV columns; this module gives each one a label an operator reads, the category and group it is listed
under, its unit for a rotary or a linear drive, and whether it matters for that kind of drive. Standard library only (no Tk)."""
import re

CATEGORIES = ("Motion", "Electrical", "Control", "Status")
GROUP_ORDER = {"Motion": ("Position", "Velocity", "Effort"), "Electrical": ("Currents", "Voltages", "Temperatures"),
               "Control": ("Commands", "Gains", "Mode"), "Status": ("Faults and status", "Sensors", "Link and timing")}
PRESETS = {"Motion": ("actuator__position__fxp_rad", "cmd:cmd__actuator__position__rad", "actuator__velocity__fxp_radps"),
           "Effort": ("actuator__effort__fxp_nm", "actuator__effortDes__fxp", "motor__effort__a__fxp"),
           "Electrical": ("motor__effort__a__fxp", "vbus_current__a__fxp", "motor__voltage__fxp_v", "driver_fet_temp_A_c"),
           "Faults": ("diag__faults_0__x", "diag__status_0__x", "ecat_miss_count")}

_RULES = [
    # (pattern on the bare name, category, group, label, rotary unit, linear unit, kinds)
    (r"^cmd__actuator__position", "Control", "Commands", "Commanded position", "rad", "m", "both"),
    (r"^cmd__actuator__velocity", "Control", "Commands", "Commanded velocity", "rad/s", "m/s", "both"),
    (r"^cmd__actuator__effort", "Control", "Commands", "Commanded effort", "N m", "N", "both"),
    (r"^cmd__motor__position", "Control", "Commands", "Commanded motor angle", "rad", "rad", "both"),
    (r"^cmd__motor__velocity", "Control", "Commands", "Commanded motor speed", "rad/s", "rad/s", "both"),
    (r"^cmd__motor__effort", "Control", "Commands", "Commanded motor current", "A", "A", "both"),
    (r"^gain__actuator_impedance_kp", "Control", "Gains", "Stiffness Kp", "N m/rad", "N/m", "both"),
    (r"^gain__actuator_impedance_kd", "Control", "Gains", "Damping Kd", "N m s/rad", "N s/m", "both"),
    (r"^control_mode$", "Control", "Mode", "Control mode", "", "", "both"),
    (r"^control_word$", "Control", "Mode", "Control word", "", "", "both"),
    (r"^status_word$", "Status", "Faults and status", "Status word", "", "", "both"),
    (r"^actuator__position", "Motion", "Position", "Output position", "rad", "m", "both"),
    (r"^aps__position", "Motion", "Position", "Absolute sensor position", "rad", "m", "both"),
    (r"^motor__position", "Motion", "Position", "Motor angle", "rad", "rad", "both"),
    (r"^A1339_angle", "Status", "Sensors", "Encoder angle (A1339)", "deg", "deg", "rotary"),
    (r"^quad_", "Status", "Sensors", None, "", "", "both"),
    (r"^stepper_position", "Status", "Sensors", "Stepper position", "", "", "linear"),
    (r"^actuator__velocity", "Motion", "Velocity", "Output velocity", "rad/s", "m/s", "both"),
    (r"^motor__velocity", "Motion", "Velocity", "Motor speed", "rad/s", "rad/s", "both"),
    (r"^actuator__effortDes", "Motion", "Effort", "Desired effort", "N m", "N", "both"),
    (r"^actuator__effort", "Motion", "Effort", "Output effort", "N m", "N", "both"),
    (r"^motor__effortDes", "Electrical", "Currents", "Desired motor current", "A", "A", "both"),
    (r"^motor__effort", "Electrical", "Currents", "Motor current (q)", "A", "A", "both"),
    (r"^motor__phase_current_([ABC])_a", "Electrical", "Currents", "Phase \\1 current", "A", "A", "both"),
    (r"^vbus_current", "Electrical", "Currents", "Bus current", "A", "A", "both"),
    (r"^motor__voltage", "Electrical", "Voltages", "Motor voltage", "V", "V", "both"),
    (r"^bus_voltage", "Electrical", "Voltages", "Bus voltage", "V", "V", "both"),
    (r"^diag__ref1p5", "Electrical", "Voltages", "1.5 V reference", "V", "V", "both"),
    (r"^driver_fet_temp_([ABC])_c", "Electrical", "Temperatures", "FET \\1 temperature", "C", "C", "both"),
    (r"^motor__core_2_temp", "Electrical", "Temperatures", "Motor core temperature", "C", "C", "both"),
    (r"^A1339_temp", "Electrical", "Temperatures", "Encoder temperature", "C", "C", "rotary"),
    (r"^diag__faults", "Status", "Faults and status", "Faults", "", "", "both"),
    (r"^diag__status", "Status", "Faults and status", "Status flags", "", "", "both"),
    (r"^A1339_(error|status|warning)$", "Status", "Sensors", "Encoder \\1 (A1339)", "", "", "rotary"),
    (r"^A1339_field_strength", "Status", "Sensors", "Encoder field strength", "mT", "mT", "rotary"),
    (r"^ecat_miss_count", "Status", "Link and timing", "EtherCAT misses", "", "", "both"),
    (r"^loop_dt_ns", "Status", "Link and timing", "Loop period", "ns", "ns", "both"),
    (r"^packet_counter", "Status", "Link and timing", "Packet counter", "", "", "both"),
    (r"^timestamp__(s|ns)$", "Status", "Link and timing", "Timestamp (\\1)", "", "", "both"),
    (r"^uptime_s", "Status", "Link and timing", "Uptime", "s", "s", "both"),
    (r"^slow_comms__mux", "Status", "Link and timing", "Slow channel mux", "", "", "both"),
]
_COMPILED = [(re.compile(p), c, g, l, ur, ul, k) for p, c, g, l, ur, ul, k in _RULES]


def describe(name, drive="rotary"):
    """{"name", "label", "category", "group", "unit", "applies", "source"} for a history key (cmd: and slow: prefixes understood)."""
    source, bare = "telemetry", name
    if name.startswith("cmd:"):
        source, bare = "command", name[4:]
    elif name.startswith("slow:"):
        source, bare = "slow", name[5:]
    for rx, cat, grp, label, ur, ul, kinds in _COMPILED:
        m = rx.match(bare)
        if m:
            lab = (rx.sub(label, bare) if label and "\\" in label else label) or _plain(bare)
            if source == "command" and cat != "Control":
                lab = "Commanded " + lab[0].lower() + lab[1:]
                cat, grp = "Control", "Commands"
            if source == "slow":
                lab += " (slow)"
            unit = ul if drive == "linear" else ur
            return {"name": name, "label": lab, "category": cat, "group": grp, "unit": unit, "applies": kinds in ("both", drive), "source": source}
    return {"name": name, "label": _plain(bare) + (" (slow)" if source == "slow" else ""), "category": "Status", "group": "Other", "unit": "", "applies": True, "source": source}


def _plain(bare):
    s = re.sub(r"__fxp(_[a-z]+)?$|__fxp__|__fxp", "", bare)
    s = re.sub(r"__(rad|radps|nm|a|v|c|m|mps|n|x|s|ns|mt)$", "", s)
    return s.replace("__", " ").replace("_", " ").strip().capitalize()


def catalog(names, drive="rotary", query=""):
    """{category: {group: [describe(...)]}} for the names that apply to the drive and match the query (words in the label or the name)."""
    from .search import matches
    out = {c: {} for c in CATEGORIES}
    for n in sorted(names):
        d = describe(n, drive)
        if not d["applies"] or not matches(query, d["label"] + " " + n + " " + d["group"] + " " + d["category"]):
            continue
        out.setdefault(d["category"], {}).setdefault(d["group"], []).append(d)
    for c in list(out):
        if not out[c]:
            del out[c]
        else:
            order = GROUP_ORDER.get(c, ())
            out[c] = dict(sorted(out[c].items(), key=lambda kv: (order.index(kv[0]) if kv[0] in order else 99, kv[0])))
            for g in out[c]:
                out[c][g].sort(key=lambda d: d["label"])
    return out


def preset(name, available):
    """The signals of a preset that exist in `available` (history keys)."""
    want = PRESETS.get(name, ())
    return [n for n in want if n in available]
