"""Headless run of the test engine against the simulator: connect through disable, all steps pass."""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from src.master import AxonMaster, SimBackend
from src.motion import Move
from src.testplan import Test, Step, TestEngine
from src.runner import MotionRunner


def test_engine_smoke(tmp_root=None):
    logs = []; state = {"m": None}
    def make():
        state["m"] = AxonMaster(SimBackend(), log=logs.append); return state["m"]
    runner = MotionRunner(lambda: state["m"], make, logs.append)
    moves = {m.move_id: m for m in (
        Move("m001", "find center", kind="find_center", speed=20.0, timeout_s=60),
        Move("m002", "ramp", kind="ramp", target=30.0, speed=30.0, accel=60.0, timeout_s=10, tolerance=0.5),
        Move("m003", "step", kind="step", amplitude=5.0, timeout_s=5, tolerance=0.3),
        Move("m004", "sweep", kind="sweep", plus_limit=40, minus_limit=40, speed=60.0, completion="continuous", timeout_s=2))}
    t = Test("t900", "engine smoke", steps=[Step("connect"), Step("select", 1), Step("enable"), Step("move", move_id="m001"),
                                            Step("move", move_id="m002"), Step("dwell", duration_s=0.3), Step("move", move_id="m003"),
                                            Step("move", move_id="m004"), Step("hold"), Step("disable")])
    eng = TestEngine(lambda: state["m"], runner, logs.append)
    assert eng.start(t, moves)
    t0 = time.time()
    while eng.running and time.time() - t0 < 90:
        time.sleep(0.1)
    try:
        assert eng.outcome == "PASS", [(r.label, r.status, r.detail) for r in eng.results]
    finally:
        state["m"].stop()
        for p in (runner.nodes and os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nodes.json"),):
            pass


if __name__ == "__main__":
    test_engine_smoke(); print("ok test_engine_smoke")
