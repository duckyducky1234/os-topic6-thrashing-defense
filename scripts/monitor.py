"""Supervisor outside the measured user service. Run from the project root."""
import csv
import json
import os
import signal
import subprocess as sp
import sys
import time
import uuid
import platform
import shutil
from pathlib import Path

import step8 as guard
from detector import Detector
from metrics import snapshot, interval, pairs, read
from mitigation import Mitigation

BASE = Path.cwd()
LIMITS = {"memory.max":64*2**20,"memory.swap.max":128*2**20,"pids.max":8}


def lab():
    guard.check(platform.node().split(".")[0]=="os-topic6-vm" and
                platform.system()=="Linux", "Only the designated lab VM is allowed")
    guard.preflight()
    reserve(True)


def reserve(initial=False):
    m = pairs("/proc/meminfo")
    guard.check(m["MemAvailable"] > (900 if initial else 640)*1024 and
                m["SwapFree"] > 512*1024 and shutil.disk_usage(".").free > 2**30,
                "Reserve violated")


def inside(unit, folder, args):
    guard.config(args)
    guard.check(int(args[0])*int(args[1])<=96, "experiment allocation cap")
    guard.LIMITS = LIMITS
    g = guard.group()
    guard.verify(g,unit)
    guard.check((g/"memory.pressure").is_file(), "Missing PSI")
    (folder/"pending").write_text(str(g))
    (folder/"pending").rename(folder/"group")
    deadline = time.monotonic()+4
    while not (folder/"go").exists():
        guard.check(time.monotonic()<deadline, "No supervisor")
        time.sleep(.01)
    if not (folder/"disabled").exists():
        os.environ["TOPIC6_DIR"] = str(folder)
    os.execv("./bin/controller",["controller",*args])


def save(path, obj):
    path.write_text(json.dumps(obj,indent=2)+"\n")


def run(folder, spec, cfg, verdict=False, off=False, validate=False):
    reserve(True)
    args = list(map(str,spec))
    guard.config(args)
    guard.check(int(args[0])*int(args[1])<=96, "experiment allocation cap")
    period = cfg["interval"]
    guard.check(.25<=period<=2, "Sampling interval out of range")
    folder = folder.resolve()
    folder.mkdir(mode=0o700)
    unit = "topic6-"+uuid.uuid4().hex[:12]+".service"
    if off:
        (folder/"disabled").touch()
    sec = int(args[2])+9
    meta = dict(unit=unit,args=args,limits=LIMITS,runtime_s=sec,config=cfg,
                mitigation=verdict,disabled=off,os=platform.freedesktop_os_release()["PRETTY_NAME"],
                kernel=platform.release(),page=os.sysconf("SC_PAGE_SIZE"),seed="42 + worker index",
                utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    save(folder/"meta.json",meta)
    cmd = ["systemd-run","--user","--collect","--wait","--pipe","--unit="+unit,
           "--working-directory="+str(BASE),"-p","MemoryMax=64M","-p","MemorySwapMax=128M",
           "-p","TasksMax=8","-p","CPUQuota=100%","-p","KillMode=control-group",
           "-p","TimeoutStopSec=2s","-p",f"RuntimeMaxSec={sec}s",sys.executable,
           str(Path(__file__).resolve()),unit,str(folder),*args]
    clock = time.monotonic
    begin = clock()
    start_cpu = time.process_time()
    detector, policy = Detector(cfg), Mitigation(folder,cfg)
    g = None
    independent = []
    rows = []
    with (folder/"service.log").open("x") as log, (folder/"samples.csv").open("x",newline="") as f, \
            (folder/"events.jsonl").open("x") as events:
        proc = sp.Popen(cmd,stdin=sp.DEVNULL,stdout=log,stderr=sp.STDOUT,
                        start_new_session=True,env=guard.ENV)
        try:
            while not (folder/"group").exists():
                guard.check(proc.poll() is None and clock()-begin<6,"Unit startup failed")
                time.sleep(.03)
            g = Path((folder/"group").read_text())
            guard.LIMITS = LIMITS
            guard.verify(g,unit)
            guard.check(read(g/"cpu.max").split()[:1]==read(g/"cpu.max").split()[1:] and
                        bool(read(g/"cpu.max")), "CPU quota mismatch")
            meta["cpu_max"] = read(g/"cpu.max").strip()
            if validate:
                for command in ("vmstat 1 6","iostat -dx 1 6","free -k","mpstat 1 5"):
                    with (folder/(command.split()[0]+".log")).open("x") as dest:
                        independent.append(sp.Popen(command.split(),stdout=dest,env=guard.ENV))
            origin = clock()
            if not off:
                prev = snapshot(g,folder,cfg["device"])
            (folder/"go").touch()
            due = origin+period
            while proc.poll() is None:
                guard.check(clock()-begin < sec+6,"Outer watchdog")
                reserve()
                if g.exists():
                    guard.check(not pairs(g/"memory.events").get("oom",0),"cgroup OOM")
                if not off and clock()>=due and g.exists():
                    try:
                        curr = snapshot(g,folder,cfg["device"])
                        row = interval(prev,curr)
                    except (OSError,ValueError,KeyError,IndexError) as exc:
                        print(json.dumps(dict(t=clock(),error=str(exc))),file=events,flush=True)
                        if not g.exists():
                            break
                        raise
                    if curr["memory.current_B"] is None and not g.exists():
                        break
                    row["elapsed_s"] = curr["t"]-origin
                    old = detector.state
                    state, why = detector.update(row)
                    action,cost = policy.update(state,row["elapsed_s"]) if verdict else ("",None)
                    row.update(state=state,reason=why,action=action,control_us=cost)
                    if old!=state or action:
                        print(json.dumps(dict(previous=old,**row)),file=events,flush=True)
                    if not rows:
                        writer = csv.DictWriter(f,fieldnames=list(row))
                        writer.writeheader()
                    writer.writerow(row)
                    f.flush()
                    rows.append(row)
                    prev = curr
                    due += period
                time.sleep(.04)
            proc.wait(timeout=3)
            guard.check(proc.returncode==0, f"Service failed: see {folder.name}/service.log")
            guard.check(off or len(rows)>=2,"No useful trace")
        finally:
            if proc.poll() is None:
                try:
                    guard.stop(unit)
                    proc.wait(timeout=5)
                except sp.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            for tool in independent:
                if tool.poll() is None:
                    tool.terminate()
                tool.wait(timeout=2)
            (folder/"reduce").unlink(missing_ok=True)
            for _ in range(30):
                if g and guard.empty(g):
                    break
                time.sleep(.05)
            meta.update(wall_s=clock()-begin,supervisor_cpu_s=time.process_time()-start_cpu,
                        cleanup=bool(g and guard.empty(g)),rc=proc.returncode)
            save(folder/"meta.json",meta)
            guard.check(meta["cleanup"],"Cannot verify group cleanup")
    print(folder.name, len(rows), "samples", "peak major/s",
          round(max([r["cg_pgmajfault_s"] or 0 for r in rows] or [0])),
          [r["action"] or r["state"] for r in rows],flush=True)
    return rows


if __name__=="__main__":
    inside(sys.argv[1],Path(sys.argv[2]),sys.argv[3:])

