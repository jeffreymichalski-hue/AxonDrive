"""Coupled motors and synchronization, on simulated buses:
  - a coupled move on two linears: the follower mirrors the leader within the skew limit
  - the skew guard: a follower that cannot keep up (held) trips the guard and both are disabled
  - strategy 1: a parallel test with a sync barrier - the fast node waits for the slow one
  - strategy 2: a timed test with sync checkpoints - both nodes start on one schedule"""
import sys, os, time, threading
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from src.master import AxonMaster, SimBackend
from src.motion import Move
from src.testplan import Test, Step, TestEngine
from src.runner import MotionRunner
from src import axon_defs as D

LIM_L = {"max_kp": 1e6, "max_kd": 1e4, "max_spring_nm": 1e6, "max_motor_current_a": 1e3, "max_velocity_radps": 10}


def setup(logs):
    masters = []
    for name in ("sim-linear-a", "sim-linear-b"):
        m = AxonMaster(SimBackend(linear=True), log=logs.append); m.bus_name = name; m.multi_bus = True; m.open_and_scan(); masters.append(m)
    r = MotionRunner(lambda node=None: masters[(node or 1) - 1], lambda: masters[0], logs.append)
    for n in (1, 2):
        assert r.select(n)[0] and r.apply_limits(LIM_L, n)[0] and r.enable(n)[0]
        t0 = time.time()
        while not (masters[n - 1].status_word & D.SW_OPERATION_ENABLED) and time.time() - t0 < 5:
            time.sleep(0.05)
        assert masters[n - 1].status_word & D.SW_OPERATION_ENABLED
        assert r.hold(20000.0, 300.0, n)[0]
    # a center for each node (a ramp is defined from the center): the simulators start at 0
    from src.motion import NodeCal
    for n in (1, 2):
        c = r._cal(n); c.center_rad = masters[n - 1].position() or 0.0; c.stop_neg_rad = c.center_rad - 0.034; c.stop_pos_rad = c.center_rad + 0.034
        c.motor_type = "linear"; c.serial = r._unit_id(n)
    return masters, r


def test_coupled_move():
    logs = []; masters, r = setup(logs)
    try:
        # a ramp (a step is a target jump: the members would see a transient skew of a few mm even on identical sims)
        mv = Move("L01", "ramp +8 mm", kind="ramp", node=1, motor_type="linear", units="mm", target=8.0, speed=20.0, accel=100.0, plus_limit=30, minus_limit=30, timeout_s=6, tolerance=0.5, kp=20000, kd=300)
        p0 = [m.position() for m in masters]
        ok, detail = r.run_coupled_move(mv, [1, 2], 0.0015, threading.Event())      # 1.5 mm skew limit
        assert ok, detail
        moved = [(m.position() - p) * 1000 for m, p in zip(masters, p0)]
        assert abs(moved[0] - moved[1]) < 0.6, moved
        print("coupled ramp: leader %.2f mm, follower %.2f mm (%s)" % (moved[0], moved[1], detail))
        # the guard: the follower is pinned (its backend stalls) so it cannot follow a 10 mm step
        # pin by giving the follower an impossible, held target each cycle through a competing thread
        stop = threading.Event()
        def hold_back():
            p = masters[1].position()
            while not stop.is_set():
                masters[1].set_targets(position_rad=p, velocity_radps=0.0); time.sleep(0.002)
        th = threading.Thread(target=hold_back, daemon=True); th.start()
        mv2 = Move("L02", "step +10 mm", kind="step", node=1, motor_type="linear", units="mm", amplitude=10.0, plus_limit=30, minus_limit=30, timeout_s=4, tolerance=0.5, kp=20000, kd=300)
        ok, detail = r.run_coupled_move(mv2, [1, 2], 0.0015, threading.Event())
        stop.set(); th.join(1)
        assert not ok and "skew" in detail, (ok, detail)
        time.sleep(0.5)
        assert not (masters[0].status_word & D.SW_OPERATION_ENABLED) and not (masters[1].status_word & D.SW_OPERATION_ENABLED), "both members must be disabled"
        print("skew guard: %s" % detail)
    finally:
        for m in masters:
            m.stop()


def test_sync_strategies():
    logs = []; masters, r = setup(logs)
    try:
        moves = {"S1": Move("S1", "step +3 mm", kind="step", node=1, motor_type="linear", units="mm", amplitude=3.0, plus_limit=30, minus_limit=30, timeout_s=3, tolerance=0.5, kp=20000, kd=300),
                 "S2": Move("S2", "step +3 mm", kind="step", node=2, motor_type="linear", units="mm", amplitude=3.0, plus_limit=30, minus_limit=30, timeout_s=3, tolerance=0.5, kp=20000, kd=300)}
        eng = TestEngine(lambda: masters[0], r, logs.append)
        # strategy 1: node 1 arrives at the barrier after a 1.5 s dwell, node 2 at once; both leave together
        par = Test("P1", "barrier", type="parallel", steps=[
            Step("dwell", 1, duration_s=1.5), Step("sync", 1, params={"label": "A", "timeout_s": 10}), Step("move", 1, move_id="S1"),
            Step("sync", 2, params={"label": "A", "timeout_s": 10}), Step("move", 2, move_id="S2")])
        assert eng.start(par, moves)
        while eng.running: time.sleep(0.05)
        assert eng.outcome == "PASS", [(x.label, x.status, x.detail) for x in eng.results]
        res = {x.label: x for x in eng.results}
        s1, s2 = res["sync 'A' (node 1)"], res["sync 'A' (node 2)"]
        assert s2.t_end - s2.t_start > 1.2, "node 2 should have waited at the barrier for node 1"
        assert abs(res["move S1 (node 1)"].t_start - res["move S2 (node 2)"].t_start) < 0.1, "the moves must leave the barrier together"
        print("barrier: node 2 waited %.2f s; moves started %.3f s apart; %s" % (s2.t_end - s2.t_start, abs(res["move S1 (node 1)"].t_start - res["move S2 (node 2)"].t_start), s1.detail))
        # strategy 2: one clock - both moves at start_s 1.0, checkpoints at 0.5
        tim = Test("T1", "one clock", type="timed", steps=[
            Step("sync", 1, start_s=0.5, params={"label": "c"}), Step("sync", 2, start_s=0.5, params={"label": "c"}),
            Step("move", 1, start_s=1.0, move_id="S1"), Step("move", 2, start_s=1.0, move_id="S2")])
        assert eng.start(tim, moves)
        while eng.running: time.sleep(0.05)
        assert eng.outcome == "PASS", [(x.label, x.status, x.detail) for x in eng.results]
        res = {x.label: x for x in eng.results}
        assert abs(res["move S1 (node 1)"].t_start - res["move S2 (node 2)"].t_start) < 0.05
        print("one clock: moves started %.3f s apart; %s" % (abs(res["move S1 (node 1)"].t_start - res["move S2 (node 2)"].t_start), res["sync 'c' (node 1)"].detail))
    finally:
        for m in masters:
            m.stop()


if __name__ == "__main__":
    test_coupled_move(); test_sync_strategies(); print("ok test_coupled_sync")
