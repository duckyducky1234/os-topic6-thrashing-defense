"""A private, per-run signal file. No global PID searches or stop signals."""
from time import perf_counter_ns


class Mitigation:
    def __init__(self, folder, cfg):
        self.flag = folder/"reduce"
        self.since = None
        self.last = -1e9
        self.cfg = cfg

    def update(self, state, t):
        start = perf_counter_ns()
        action = ""
        if self.since is None and state=="THRASHING" and t-self.last >= self.cfg["cooldown"]:
            self.flag.touch(exist_ok=False)
            self.since = t
            action = "reduce"
        elif self.since is not None and state=="NORMAL" and t-self.since >= self.cfg["hold"]:
            self.flag.unlink()
            self.since = None
            self.last = t
            action = "restore"
        return action, (perf_counter_ns()-start)/1000

