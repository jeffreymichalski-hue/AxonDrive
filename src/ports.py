"""Motor port order: which Ethernet ports carry the EtherCAT buses, and in what order.

The motors are numbered in bus order, and the buses are opened in the order of the ticked ports on the Connection page. Left to itself
that order is the order Linux found the adapters, which follows the USB hub port each one is plugged into: move a plug and the motors
change places. A saved port order fixes it. The saved ports are listed first, in the saved order, and ticked; every other wired port is
listed after them, unticked. The names stay with the adapters when udev rules name them by hardware address (ethercat_R1, ...).

The order belongs to this computer, not to a robot, so it is an application setting (axondrive_settings.json, key "motor_ports"), not
part of a system configuration: the system configuration is only chosen after the buses are open, from the motors found.

Only the stdlib is needed to import this file.
"""
from typing import List, Sequence, Tuple

from . import motion as _motion

KEY = "motor_ports"
# wired Ethernet only: kernel names en* / eth*, never loopback, Wi-Fi, bridges, docker or virtual links
SKIP = ("lo", "wl", "docker", "veth", "br-", "virbr", "tun", "tap", "vmnet", "vbox")
MOTOR_PREFIX = "ethercat"          # a port named for an EtherCAT bus (by a udev rule) is taken to be a motor port


def wired(adapters: Sequence[Tuple[str, str]]) -> List[Tuple[str, str]]:
    """The adapters the Connection page offers, in the order they were found."""
    return [(n, d) for n, d in adapters if n.startswith(("en", "eth")) and not n.startswith(SKIP)]


def saved_order() -> List[str]:
    """The saved motor ports, in order; [] when none is saved."""
    v = _motion.load_settings().get(KEY)
    if not isinstance(v, list):
        return []
    out = []
    for n in v:
        if isinstance(n, str) and n.strip() and n.strip() not in out:
            out.append(n.strip())
    return out


def save_order(names: Sequence[str]) -> List[str]:
    names = [n for i, n in enumerate(names) if n and n not in names[:i]]
    _motion.save_settings({KEY: list(names)})
    return list(names)


def clear_order():
    _motion.save_settings({KEY: []})


def arrange(adapters: Sequence[Tuple[str, str]], saved: Sequence[str]):
    """Order and tick the wired adapters. Returns (entries, missing): entries are (name, description, ticked) in list order; missing
    are the saved ports that are not present.

    With a saved order: the saved ports first, in that order, ticked; the others after them, unticked.
    Without one: ports named ethercat* first and ticked, the others unticked; when no port has such a name, every wired port is
    ticked, in the order found (as before 0.8.122)."""
    w = wired(adapters)
    desc = dict(w)
    if saved:
        first = [n for n in saved if n in desc]
        rest = [n for n, _ in w if n not in first]
        return [(n, desc[n], True) for n in first] + [(n, desc[n], False) for n in rest], [n for n in saved if n not in desc]
    named = [n for n, _ in w if n.startswith(MOTOR_PREFIX)]
    if named:
        return [(n, desc[n], True) for n in named] + [(n, desc[n], False) for n, _ in w if n not in named], []
    return [(n, d, True) for n, d in w], []


def move(names: Sequence[str], name: str, delta: int) -> List[str]:
    """The list with one name moved up (-1) or down (+1); unchanged at either end."""
    out = list(names)
    if name not in out:
        return out
    i = out.index(name); j = i + delta
    if 0 <= j < len(out):
        out[i], out[j] = out[j], out[i]
    return out
