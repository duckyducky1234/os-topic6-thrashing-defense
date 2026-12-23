"""Functional tests and bounded failure injection, using only project children."""
import os
import sys
import time
import signal
import subprocess as sp
import tempfile
import json
from pathlib import Path

sys.path.insert(0,"scripts")
from monitor import lab, guard, LIMITS
from detector import Detector
from mitigation import Mitigation
from metrics import interval, delta

def require(ok, message):
    if not ok:
        raise AssertionError(message)


def test(name, function):
    try:
        function()
        print("PASS",name,flush=True)
    except BaseException:
        print("FAIL",name,flush=True)
        raise


def inject(kind):
    # This function runs inside its own verified service.
    guard.LIMITS = LIMITS
    g = guard.group()
    guard.verify(g,sys.argv[2])
    p = sp.Popen("./bin/controller 2 8 2 random 1 8".split(),stdout=sp.DEVNULL)
    children = Path(f"/proc/{p.pid}/task/{p.pid}/children")
    deadline = time.monotonic()+1.5
    while time.monotonic()<deadline:
        ids = children.read_text().split()
        if len(ids)==2 and all(Path(f"/proc/{pid}/comm").read_text().strip()=="workload" for pid in ids):
            break
        time.sleep(.01)
    else:
        raise RuntimeError("Missing live workers")
    fd = os.pidfd_open(int(ids[0]))
    try:
        if kind=="controller interruption":
            p.send_signal(signal.SIGINT)
        elif kind=="worker failure":
            signal.pidfd_send_signal(fd,signal.SIGKILL)
        else:
            signal.pidfd_send_signal(fd,signal.SIGSTOP)
        require(p.wait(timeout=11)!=0,"Unexpected success")
        require(all(not Path("/proc",pid).exists() for pid in ids),"Orphan or zombie")
        require((g/"cgroup.procs").read_text().split()==[str(os.getpid())],"Residual task")
    finally:
        os.close(fd)


def bounded(kind):
    import uuid
    unit = "topic6-test-"+uuid.uuid4().hex[:10]+".service"
    sp.run(["systemd-run","--user","--pipe","--wait","--collect","--unit="+unit,
            "--working-directory="+str(Path.cwd()),"-p","MemoryMax=64M","-p","MemorySwapMax=128M",
            "-p","TasksMax=8","-p","RuntimeMaxSec=14","-p","TimeoutStopSec=2",
            "-p","KillMode=control-group",sys.executable,str(Path(__file__).resolve()),kind,unit],
           check=True,timeout=20)


def state_test():
    cfg = dict(json.loads(Path("config/default.json").read_text()),reference=1000)
    d = Detector(cfg)
    def feed(p,f,v):
        return d.update(dict(cg_some_pct=p,cg_pgmajfault_s=f,ops_s=v,memory_pct=98))[0]
    require(all(feed(0,150,1000)=="NORMAL" for _ in range(4)),"High-memory false positive")
    require(feed(90,0,1)=="NORMAL","CPU-only slowdown")
    require(feed(80,200,2)=="WARNING","First confirmation")
    require(feed(80,200,2)=="THRASHING","Missing detection")
    require(feed(0,0,900)=="RECOVERING" and feed(0,0,900)=="NORMAL","Hysteresis")
    for _ in range(2):
        d.update(dict(cg_some_pct=1,cg_pgmajfault_s=900,ops_s=20,cg_workingset_refault_anon_s=500))
    require(d.state=="THRASHING","Refault regression")
    with tempfile.TemporaryDirectory() as tmp:
        m = Mitigation(Path(tmp),cfg)
        require(m.update("THRASHING",1)[0]=="reduce" and m.flag.exists(),"No cap")
        require(not m.update("NORMAL",3)[0],"Early release")
        require(m.update("NORMAL",6)[0]=="restore" and not m.flag.exists(),"No recovery")
        require(not m.update("THRASHING",7)[0],"Cooldown")


def metric_test():
    a = dict(t=2,cg_pgfault=4,cg_pgmajfault=1,cg_some_us=100,ops=55)
    b = dict(t=4,cg_pgfault=24,cg_pgmajfault=5,cg_some_us=500100,ops=3)
    r = interval(a,b)
    require(r["cg_minor_s"]==8 and r["cg_some_pct"]==25,"Counter math")
    require(r["ops_s"] is None and r["vm_full_pct"] is None and delta(7,3) is None,"Reset")


def main():
    lab()
    test("counter deltas, PSI, missing values and resets",metric_test)
    test("high memory, confirmation, hysteresis, mitigation and cooldown",state_test)
    test("Step 8 allocation, rejection, timeout and cleanup",guard.tests)
    for label,args in [("invalid memory","1 0 2 random 1 1"),("invalid stride","1 4 2 sequential 257 1"),
                       ("invalid duration","1 4 0 random 1 2"),("invalid mode","1 4 2 unknown 1 2"),
                       ("invalid working set","1 8 2 hot 1 10"),("invalid count","0 8 2 random 1 4"),
                       ("over budget","4 129 2 random 1 4")]:
        test(label,lambda:guard.run(args.split(),"reject"))
    for kind in ("worker failure","controller interruption","stopped worker timeout"):
        test(kind+" + no orphan/zombie",lambda:bounded(kind))
    print("SUITE PASS",flush=True)


if __name__=="__main__":
    if len(sys.argv)>1:
        inject(sys.argv[1])
    else:
        main()

