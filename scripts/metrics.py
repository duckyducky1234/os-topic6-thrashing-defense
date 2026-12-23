"""Read counters in their native scope. Missing optional counters stay blank."""
from pathlib import Path
from time import monotonic
from datetime import datetime, timezone
import os
import csv

PAGE = os.sysconf("SC_PAGE_SIZE")


def read(path):
    try:
        return Path(path).read_text()
    except OSError:
        return ""


def pairs(path):
    rows = (x.split() for x in read(path).splitlines())
    return {x[0].rstrip(":"): int(x[1]) for x in rows if len(x)>1 and x[1].isdigit()}


def delta(a, b):
    if a is not None and b is not None and b >= a:
        return b-a


def psi(path):
    return {x.split()[0]: int(x.split("total=")[1]) for x in read(path).splitlines()
            if "total=" in x and x.split("total=")[1].isdigit()}


def snapshot(g, directory, device):
    d = dict(t=monotonic(), utc=datetime.now(timezone.utc).isoformat())
    cpu = read("/proc/stat").splitlines()[0].split()[1:9]
    for k, v in zip("user nice system idle iowait irq softirq steal".split(),cpu):
        d["ticks_"+k] = int(v)
    mem = pairs("/proc/meminfo")
    for k in ("MemTotal","MemAvailable","SwapTotal","SwapFree"):
        d[k+"_KiB"] = mem[k]
    d["used_KiB"] = mem["MemTotal"]-mem["MemAvailable"]
    d["memory_pct"] = d["used_KiB"]*100/mem["MemTotal"]
    d["swap_used_KiB"] = mem["SwapTotal"]-mem["SwapFree"]
    for scope, path, names in [
        ("vm","/proc/vmstat","pgfault pgmajfault pswpin pswpout pgscan_kswapd pgscan_direct pgsteal_kswapd pgsteal_direct"),
        ("cg",g/"memory.stat","pgfault pgmajfault pgscan pgsteal workingset_refault_anon"),
        ("event",g/"memory.events","max high oom oom_kill"),
        ("cg",g/"cpu.stat","usage_usec throttled_usec")]:
        data = pairs(path)
        for key in names.split():
            d[scope+"_"+key] = data.get(key)
    for scope,path in [("vm","/proc/pressure/memory"),("cg",g/"memory.pressure")]:
        values = psi(path)
        for key in ("some","full"):
            d[scope+"_"+key+"_us"] = values.get(key)
    for key in ("memory.current","memory.swap.current"):
        value = read(g/key).strip()
        d[key+"_B"] = int(value) if value.isdigit() else None
    disk = next((x.split()[3:] for x in read("/proc/diskstats").splitlines()
                 if x.split()[2]==device), [])
    for key,i in zip(("reads","rsectors","read_ms","writes","wsectors","write_ms","busy_ms"),(0,2,3,4,6,7,9)):
        d["disk_"+key] = int(disk[i]) if len(disk)>i else None
    io = [x.split("=") for r in read(g/"io.stat").splitlines() for x in r.split()[1:]]
    for key in ("rbytes","wbytes"):
        nums = [int(v) for k,v in io if k==key]
        d["cg_"+key] = sum(nums) if nums else None
    rss = ops = pages = 0
    ids, phases, latency = [], [], []
    for trace in sorted(directory.glob("worker-*.csv")):
        pid = trace.stem.split("-")[1]
        # Ignore incomplete trailing writes. Retain completed workers' final counts.
        lines = read(trace).split("\n")[:-1]
        if len(lines)<2:
            continue
        row = next(csv.reader([lines[-1]]))
        phases.append(row[1])
        pages += int(row[2])
        ops += int(row[3])
        if row[4]:
            latency.append(float(row[4]))
        proc = Path("/proc")/pid
        stat = read(proc/"stat").rpartition(") ")[2].split()
        if len(stat)>19 and pid in read(g/"cgroup.procs").split():
            ids.append(f"{pid}@{stat[19]}:{stat[7]}:{stat[9]}")
            rss += pairs(proc/"status").get("VmRSS",0)
    d.update(worker_stat="|".join(ids), rss_KiB=rss if ids else None,
             phase="|".join(sorted(set(phases))), active_MiB=pages*PAGE/2**20,
             ops=ops if phases else None, last_batch_us=max(latency,default=None))
    return d


def interval(old, new):
    dt = new["t"]-old["t"]
    if dt<=0:
        raise ValueError("nonpositive interval")
    out = dict(new,dt=dt)
    def diff(k):
        return delta(old.get(k),new.get(k))
    def rate(k, factor=1):
        v = diff(k)
        return v*factor/dt if v is not None else None
    ticks = {k:diff(k) for k in new if k.startswith("ticks_")}
    total = sum(ticks.values()) if ticks and None not in ticks.values() else 0
    for k,v in ticks.items():
        out[k[6:]+"_pct"] = 100*v/total if total else None
    out["cpu_pct"] = (100-sum(out[k+"_pct"] for k in ("idle","iowait","steal"))) if total else None
    for scope in ("vm","cg"):
        for key in ("some","full"):
            out[scope+"_"+key+"_pct"] = rate(scope+"_"+key+"_us",1e-4)
        for key in ("pgfault","pgmajfault"):
            out[scope+"_"+key+"_s"] = rate(scope+"_"+key)
        a,b = rate(scope+"_pgfault"),rate(scope+"_pgmajfault")
        out[scope+"_minor_s"] = a-b if a is not None and b is not None and a>=b else None
    for key in ("cg_pgscan","cg_pgsteal","cg_workingset_refault_anon","ops","cg_rbytes","cg_wbytes"):
        out[key+"_s"] = rate(key)
    for direction in ("in","out"):
        out["swap_"+direction+"_KiB_s"] = rate("vm_pswp"+direction,PAGE/1024)
    out["disk_read_KiB_s"] = rate("disk_rsectors",.5)
    out["disk_write_KiB_s"] = rate("disk_wsectors",.5)
    out["disk_busy_pct"] = rate("disk_busy_ms",.1)
    out["cg_cpu_pct"] = rate("cg_usage_usec",1e-4)
    vals = [diff("disk_"+k) for k in ("reads","writes","read_ms","write_ms")]
    out["await_ms"] = sum(vals[2:])/sum(vals[:2]) if None not in vals and sum(vals[:2]) else None
    return out

