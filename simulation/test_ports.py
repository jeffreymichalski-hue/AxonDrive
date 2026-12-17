"""0.8.122: the motor port order (src/ports.py) and its controls on the Connection page."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from src import motion as M
from src import ports as P

FOUND = [("lo", "loopback"), ("enp129s0", "laptop port"), ("enxd8d090363196", "dock"), ("ethercat_L1", "usb"), ("ethercat_R1", "usb"),
         ("ethercat_L2", "usb"), ("eth_livox", "usb"), ("wlp3s0", "wifi"), ("docker0", "bridge")]


def _tmp_settings():
    tmp = tempfile.mkdtemp()
    old = M.settings_path
    M.settings_path = lambda: os.path.join(tmp, "s.json")
    return old


def test_wired_keeps_only_wired_ports_in_the_order_found():
    assert [n for n, _ in P.wired(FOUND)] == ["enp129s0", "enxd8d090363196", "ethercat_L1", "ethercat_R1", "ethercat_L2", "eth_livox"]


def test_saved_order_comes_first_and_ticked_and_the_rest_unticked():
    entries, missing = P.arrange(FOUND, ["ethercat_R1", "ethercat_L1", "ethercat_L2"])
    assert [(n, on) for n, _, on in entries] == [("ethercat_R1", True), ("ethercat_L1", True), ("ethercat_L2", True),
                                                 ("enp129s0", False), ("enxd8d090363196", False), ("eth_livox", False)]
    assert missing == []


def test_the_saved_order_does_not_depend_on_the_order_found():
    shuffled = [FOUND[5], FOUND[3], FOUND[1], FOUND[4], FOUND[6], FOUND[2]]
    entries, _ = P.arrange(shuffled, ["ethercat_R1", "ethercat_L1", "ethercat_L2"])
    assert [n for n, _, on in entries if on] == ["ethercat_R1", "ethercat_L1", "ethercat_L2"]


def test_a_saved_port_that_is_gone_is_reported_and_not_replaced():
    found = [a for a in FOUND if a[0] != "ethercat_L1"]
    entries, missing = P.arrange(found, ["ethercat_R1", "ethercat_L1", "ethercat_L2"])
    assert missing == ["ethercat_L1"]
    assert [n for n, _, on in entries if on] == ["ethercat_R1", "ethercat_L2"]


def test_without_a_saved_order_ports_named_ethercat_are_first_and_ticked():
    entries, missing = P.arrange(FOUND, [])
    assert [(n, on) for n, _, on in entries] == [("ethercat_L1", True), ("ethercat_R1", True), ("ethercat_L2", True),
                                                 ("enp129s0", False), ("enxd8d090363196", False), ("eth_livox", False)]
    assert missing == []


def test_without_a_saved_order_or_named_ports_every_wired_port_is_ticked_as_before():
    entries, _ = P.arrange([("lo", ""), ("enp129s0", "a"), ("enx00e04c000001", "b"), ("wlan0", "")], [])
    assert [(n, on) for n, _, on in entries] == [("enp129s0", True), ("enx00e04c000001", True)]


def test_move_up_and_down_and_the_ends():
    names = ["a", "b", "c"]
    assert P.move(names, "b", -1) == ["b", "a", "c"] and P.move(names, "b", +1) == ["a", "c", "b"]
    assert P.move(names, "a", -1) == names and P.move(names, "c", +1) == names and P.move(names, "x", 1) == names
    assert names == ["a", "b", "c"]


def test_save_load_and_clear_keep_the_other_settings():
    old = _tmp_settings()
    try:
        M.save_settings({"theme": "light"})
        assert P.saved_order() == []
        assert P.save_order(["ethercat_R1", "ethercat_L1", "ethercat_R1", "", "ethercat_L2"]) == ["ethercat_R1", "ethercat_L1", "ethercat_L2"]
        assert P.saved_order() == ["ethercat_R1", "ethercat_L1", "ethercat_L2"] and M.load_settings()["theme"] == "light"
        P.clear_order()
        assert P.saved_order() == [] and M.load_settings()["theme"] == "light"
        M.save_settings({P.KEY: "not a list"})
        assert P.saved_order() == []
    finally:
        M.settings_path = old


def test_connection_page_orders_saves_and_refuses_a_missing_port():
    import test_gui_stubs as T
    G = T._gui()
    old = _tmp_settings()
    real = G.PysoemBackend.adapters
    found = list(FOUND)
    G.PysoemBackend.adapters = staticmethod(lambda: list(found))
    errors = []
    try:
        app = G.AxonGui(simulate=False, launcher=True)
        app._error = lambda title, msg: errors.append((title, msg))
        app._refresh_adapters()
        assert [n for n, v in app.if_vars.items() if v.get()] == ["ethercat_L1", "ethercat_R1", "ethercat_L2"]         # no saved order: named ports, as found
        assert "No motor port order is saved" in app.lbl_ports.opts["text"]
        app._move_port("ethercat_R1", -1)
        assert list(app.if_vars)[:3] == ["ethercat_R1", "ethercat_L1", "ethercat_L2"] and not app.if_vars["enp129s0"].get()   # ticks survive a move
        app._save_port_order()
        assert P.saved_order() == ["ethercat_R1", "ethercat_L1", "ethercat_L2"] and "ethercat_R1, ethercat_L1, ethercat_L2" in app.lbl_ports.opts["text"]
        found[:] = [FOUND[5], FOUND[4], FOUND[3], FOUND[1]]                                                              # the adapters moved to other hub ports
        app._refresh_adapters()
        assert [n for n, v in app.if_vars.items() if v.get()] == ["ethercat_R1", "ethercat_L1", "ethercat_L2"]
        found[:] = [a for a in FOUND if a[0] != "ethercat_L1"]                                                           # one adapter unplugged
        app._refresh_adapters()
        assert app._ports_missing == ["ethercat_L1"]
        app._open()
        assert errors and errors[-1][0] == "Motor port not found" and "ethercat_L1" in errors[-1][1]
        assert app.buses == [] and app.lbl_connect.opts["text"] == "failed" and "ethercat_L1" in app._connect_error
        app._clear_port_order()
        assert P.saved_order() == [] and app._ports_missing == []
    finally:
        G.PysoemBackend.adapters = real
        M.settings_path = old
