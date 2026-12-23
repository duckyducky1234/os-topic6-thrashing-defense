"""Read-only consistency checks for the submitted campaign. No workload or network."""
from pathlib import Path
import csv
import hashlib
import json
import math
import re
import sys


def check(ok, message):
    if not ok:
        raise ValueError(message)


def rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def main():
    for line in Path("logs/source.sha256").read_text(encoding="utf-8").splitlines():
        expected, name = line.split()
        check(hashlib.sha256(Path(name).read_bytes()).hexdigest()==expected, name)
    print("PASS measured source fingerprints")
    ident = "20261222T113625Z-benchmark-8b0b8"
    base = Path("results/raw")/ident
    tables = Path("results/processed")/ident
    charts = Path("results/charts")/ident
    summaries = rows(tables/"runs.csv")
    check(len(summaries)==42 and (base/"COMPLETE").exists(),"Incomplete campaign")
    meta = list(base.glob("*/meta.json"))
    check(len(meta)==46,"Unit count")
    for p in meta:
        m = json.loads(p.read_text(encoding="utf-8"))
        check(m["cleanup"] and m["rc"]==0 and m["limits"]==
              {"memory.max":67108864,"memory.swap.max":134217728,"pids.max":8},str(p))
    print("PASS all 46 groups returned success and were emptied")
    counts = dict(TP=0,TN=0,FP=0,FN=0)
    for result in summaries:
        folder = base/result["run"]
        data = rows(folder/"samples.csv")
        service = (folder/"service.log").read_text(encoding="utf-8")
        rates = re.findall(r"Accesses per second: ([\d.]+)",service)
        check(len(rates)==int(result["workers"]) and
              math.isclose(sum(map(float,rates)),float(result["ops_s"])),str(folder))
        if result["case"]=="Off":
            check(not data and not list(folder.glob("worker-*.csv")),"Instrumented off run")
            continue
        check(len(data)>=4 and any(r["ops_s"] for r in data), "No live progress")
        check(all(float(r["MemAvailable_KiB"])>640*1024 and
                  int(r["event_oom"] or 0)==0 and float(r["dt"])>0 for r in data),str(folder))
        check(all(float(b["t"])>float(a["t"]) for a,b in zip(data,data[1:])),"Non-monotonic")
        if result["case"].endswith("_defense"):
            check([r["action"] for r in data if r["action"]]==["reduce","restore"],str(folder))
            check(any(float(r["active_MiB"])==10 and r["state"]=="NORMAL" for r in data),str(folder))
            continue
        positive = sum(float(r["swap_in_KiB_s"] or 0)>256 and
                       float(r["disk_read_KiB_s"] or 0)>256 and
                       int(r["memory.swap.current_B"] or 0)>0 for r in data)>=2
        alarm = any(r["state"]=="THRASHING" for r in data)
        label = ("T" if alarm==positive else "F")+("P" if alarm else "N")
        check(result["classification"]==label,str(folder))
        counts[label] += 1
    check(counts==json.loads((tables/"confusion.json").read_text(encoding="utf-8")),"Scoring mismatch")
    print("PASS trace and summary checks",counts)
    for ext in ("png","pdf"):
        paths = list(charts.glob("*."+ext))
        check(len(paths)==10 and all(p.stat().st_size>1000 for p in paths),ext)
    print("PASS chart inventory")
    check("REBUILD_PASS" in Path("logs/reproduction.log").read_text(encoding="utf-8"),"Rebuild")
    check("SUITE PASS" in Path("logs/demo-verified.log").read_text(encoding="utf-8"),"Demo")
    print("PASS reproduction and demo logs")


if __name__=="__main__":
    try:
        main()
    except Exception as error:
        print("FAIL",error,file=sys.stderr)
        raise SystemExit(1)

