"""Sequential campaign with fresh calibration, safety gates and immutable runs."""
from pathlib import Path
from statistics import median
import argparse
import fcntl
import json
import os
import signal
import subprocess
import time
import uuid

from monitor import run, lab, save, guard


def calibrate(folder, cfg):
    rows = run(folder/"calibration",[1,32,7,"random",1,32],dict(cfg,reference=1),validate=True)
    data = [r for r in rows[1:] if r["ops_s"] and r["cg_some_pct"] is not None and
            r["cg_pgmajfault_s"] is not None]
    guard.check(len(data)>=2,"Calibration incomplete")
    cfg["reference"] = median(r["ops_s"] for r in data)
    cfg["major"] = max(cfg["major"], 3*max(r["cg_pgmajfault_s"] for r in data))
    cfg["psi"] = max(cfg["psi"], 3*max(r["cg_some_pct"] for r in data))
    guard.check(cfg["psi"]<40 and cfg["major"]<100 and cfg["reference"]>100000,
                "Unstable calibration")
    save(folder/"thresholds.json",cfg)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode",choices=["probe","demo","benchmark"])
    parser.add_argument("--interval",type=float)
    opts = parser.parse_args()
    lab()
    lock = open(f"/run/user/{os.getuid()}/topic6.lock","a")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    def stop(*_):
        raise KeyboardInterrupt
    for sig in (signal.SIGTERM,signal.SIGHUP):
        signal.signal(sig,stop)
    folder = Path("results/raw")/(time.strftime("%Y%m%dT%H%M%SZ",time.gmtime())+"-"+opts.mode+"-"+uuid.uuid4().hex[:5])
    folder.mkdir(parents=True,exist_ok=False)
    print(folder,flush=True)
    cfg = json.loads(Path("config/default.json").read_text())
    if opts.interval is not None:
        cfg["interval"] = opts.interval
    scenarios = json.loads(Path("config/experiments.json").read_text())
    save(folder/"plan.json",scenarios)
    with (folder/"environment.log").open("x") as out:
        for cmd in ("uname -srmo","free -k","swapon --show","gcc --version","python3 --version",
                    "cat /proc/sys/vm/swappiness","lsblk -dn -o NAME,SIZE,TYPE"):
            subprocess.run(cmd.split(),stdout=out,check=True)
    calibrate(folder,cfg)
    if opts.mode!="probe":
        for mb in (48,64,72):
            run(folder/f"ramp-{mb}",[1,mb,5,"random",1,mb],cfg)
        for rep in range(1,4 if opts.mode=="benchmark" else 2):
            order = list(scenarios) if opts.mode=="benchmark" else ["A","B","C","D_defense"]
            if rep%2==0:
                order.reverse()
            for name in order:
                run(folder/f"{name}-{rep}",scenarios[name],cfg,name.endswith("_defense"),name=="Off")
                time.sleep(.5)
    (folder/"COMPLETE").touch()


if __name__=="__main__":
    main()

