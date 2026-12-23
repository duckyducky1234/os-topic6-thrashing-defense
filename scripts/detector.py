"""Online confirmation and hysteresis for memory contention."""
from collections import deque


class Detector:
    def __init__(self, cfg):
        self.cfg = cfg
        self.state = "NORMAL"
        self.window = deque(maxlen=cfg["confirm"])
        self.clear = 0

    def update(self, r):
        p, f, v = (r.get(x) for x in ("cg_some_pct","cg_pgmajfault_s","ops_s"))
        c = self.cfg
        if None in (p, f, v):
            self.window.clear()
            self.clear = 0
            return self.state, "missing interval"
        refault = r.get("cg_workingset_refault_anon_s") or 0
        pressure = p >= c["psi"] or refault >= c["refault"]
        bad = pressure and f >= c["major"] and v <= c["reference"]*c["fraction"]
        self.window.append(bad)
        quiet = refault < c["refault"]/2 and p < c["psi"]/2 and f < c["major"]/2
        self.clear = self.clear+1 if quiet else 0
        if len(self.window)==self.window.maxlen and all(self.window):
            self.state = "THRASHING"
        elif self.state in ("THRASHING","RECOVERING"):
            if self.clear >= c["quiet"]:
                self.state = "NORMAL"
            elif quiet:
                self.state = "RECOVERING"
            elif bad:
                self.state = "THRASHING"
        else:
            self.state = "WARNING" if bad else "NORMAL"
        return self.state, ("PSI or refault + major faults + lost progress" if bad else
                            "below exit thresholds" if quiet else "unconfirmed")

