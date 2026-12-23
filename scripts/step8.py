#!/usr/bin/env python3
"""Run from the os-topic6 directory. No sudo. Requires systemd --user and cgroup v2."""
import os, sys, signal, time, subprocess as sp, uuid, tempfile, re, shutil
from pathlib import Path

ROOT = Path.cwd()
SELF = Path(__file__).resolve()
CG = Path('/sys/fs/cgroup')
LIMITS = {'memory.max': 640*1024**2, 'memory.swap.max':128*1024**2, 'pids.max':8}
ENV = dict(os.environ, LC_ALL='C', SYSTEMD_COLORS='0')
def check(ok,msg):
    if not ok:
        raise RuntimeError(msg)

def group():
    rel = next(s[3:] for s in Path('/proc/self/cgroup').read_text().splitlines() if s.startswith('0::'))
    return CG / rel.lstrip('/')

def verify(g, unit):
    check(g.name == unit and g.is_relative_to(CG), 'Unexpected cgroup')
    for key,value in LIMITS.items():
        actual = (g/key).read_text().strip()
        check(actual == str(value), f'{key}: expected {value}, got {actual}')

def inside(unit,marker,args):
    g = group()
    verify(g,unit)
    print('LIMITS OK',g, LIMITS,flush=True)
    Path(marker).write_text(str(g))
    if args == ['probe']:
        print('PROBE START',flush=True)
        time.sleep(12)
        print('PROBE END',flush=True)
        return
    os.execv('./bin/controller',['./bin/controller',*args])

def config(args):
    check(len(args)==6,'Use: python3 scripts/step8.py N MiB seconds mode stride working_MiB')
    n,m,t,mode,s,w=args
    check(all(re.fullmatch('[0-9]{1,4}',v) for v in (n,m,t,s,w)), 'Invalid number')
    n,m,t,s,w=map(int,(n,m,t,s,w))
    check(1<=n<=4 and 1<=m and n*m<=512, 'Require 1-4 workers, total allocation <=512 MiB')
    check(1<=t<=30 and 1<=w<=m, 'Invalid duration or working set')
    check(args[0]==str(n), "Use worker count without leading zeros")
    check(mode in ('sequential','random','hot','phased'), 'Invalid mode')
    check(1<=s<=min(1024,w*1048576//os.sysconf('SC_PAGE_SIZE')) and (mode=='sequential' or s==1),'Invalid stride')
    check(mode!='phased' or (w>=8 and t%3==0), 'phased: working set >=8 MiB, duration divisible by 3')

def preflight():
    check(os.geteuid()!=0,'Run as your normal SSH user, without sudo.')
    check((CG/'cgroup.controllers').is_file(),'cgroup v2 unavailable')
    for name in ('systemctl','systemd-run'):
        check(shutil.which(name),name+' missing')
    for f in ('bin/controller','bin/workload'):
        check(os.access(f,os.X_OK),'Missing executable: '+f)
    sp.run(['systemctl','--user','show-environment'],stdout=sp.DEVNULL,timeout=5,check=True)

def stop(unit):
    sp.run(['systemctl','--user','stop',unit],timeout=8,env=ENV,check=False)

def empty(g):
    try:
        return 'populated 0' in (g/'cgroup.events').read_text().splitlines()
    except FileNotFoundError:
        return not g.exists()

def run(args, kind='normal'):
    sec=2 if kind=='timeout' else 40
    unit='topic6-'+uuid.uuid4().hex[:12]+'.service'
    print('UNIT',unit,flush=True)
    with tempfile.TemporaryDirectory(dir=ROOT) as work:
        mark=Path(work)/'group'
        log=Path(work)/'output'
        cmd=['systemd-run','--user','--wait','--pipe','--collect','--unit='+unit,
             '--working-directory='+str(ROOT),'-p','MemoryMax=640M','-p','MemorySwapMax=128M',
             '-p','TasksMax=8','-p','KillMode=control-group','-p','TimeoutStopSec=3s',
             '-p','RuntimeMaxSec='+str(sec)+'s',sys.executable,str(SELF),'--inside',unit,str(mark),*args]
        t0=time.monotonic()
        interrupted=False
        sent=False
        g=None
        with log.open('w') as f:
            p=sp.Popen(cmd,stdout=f,stderr=sp.STDOUT,stdin=sp.DEVNULL,start_new_session=True,env=ENV)
            try:
                while p.poll() is None:
                    if mark.exists() and mark.stat().st_size:
                        g=Path(mark.read_text())
                    if kind=='interrupt' and g and not sent and g.exists():
                        try:
                            if len((g/'cgroup.procs').read_text().splitlines())>=3:
                                sent=True
                                os.kill(os.getpid(),signal.SIGINT)
                        except FileNotFoundError:
                            pass
                    check(time.monotonic()-t0 < sec+12,'Watchdog expired')
                    time.sleep(.05)
            except KeyboardInterrupt:
                interrupted=True
                print('SIGINT: stopping '+unit,flush=True)
            finally:
                if p.poll() is None:
                    # Allow a just-submitted unit to register before stopping it.
                    for _ in range(20):
                        if mark.exists() or p.poll() is not None:
                            break
                        time.sleep(.05)
                    stop(unit)
                    try:
                        p.wait(timeout=5)
                    except sp.TimeoutExpired:
                        stop(unit)
                        p.kill()
                        p.wait()
        dt=time.monotonic()-t0
        out=log.read_text(errors='replace')
        print(out,flush=True)
        if not g and mark.exists():
            g=Path(mark.read_text())
        check(g and g.name==unit and g.is_relative_to(CG),'No verified cgroup. See systemd output above.')
        for _ in range(30):
            if empty(g):
                break
            time.sleep(.1)
        check(empty(g),'Check remaining tasks: systemctl --user status '+unit)
        print('CLEANUP OK',unit,flush=True)
        if interrupted and not sent:
            raise SystemExit(130)
        if kind=='interrupt':
            check(sent and interrupted,'No SIGINT with two workers')
        elif kind=='timeout':
            check('PROBE START' in out and 'PROBE END' not in out and p.returncode!=0 and 1.8<=dt<10 and 'timeout' in out.lower(),'Timeout not confirmed')
        elif kind=='reject':
            check(p.returncode!=0 and 'Error:' in out and 'created. PID:' not in out,'Invalid input not rejected')
        else:
            check(p.returncode==0 and 'Failed workers: 0' in out and 'Successful workers: '+args[0] in out,'Controller failed')
        return out

def tests():
    out=run('2 32 3 phased 1 32'.split())
    records={}
    for pid,phase in re.findall(r'PHASE pid=(\d+) phase=(\d+)',out):
        records.setdefault(pid,[]).append(phase)
    check(len(records)==2 and all(v==['1','2','3'] for v in records.values()),'Missing phase records')
    print('PASS 1: two workers, three phases each')
    for i,args in enumerate(('4 256 3 sequential 1 128','5 16 3 sequential 1 16','1 16 3 sequential 1 32'),2):
        run(args.split(),'reject')
        print('PASS',i,'rejected',args)
    run(['probe'],'timeout')
    print('PASS 5: systemd timeout')
    run('2 32 10 sequential 1 32'.split(),'interrupt')
    print('PASS 6: SIGINT and group cleanup')
    print('STEP 8 PASS')

if __name__=='__main__':
    try:
        args=sys.argv[1:]
        if args[:1]==['--inside']:
            inside(args[1],args[2],args[3:])
        else:
            preflight()
            if args==['--test']:
                tests()
            else:
                config(args)
                run(args)
    except (RuntimeError,OSError,sp.SubprocessError,StopIteration) as exc:
        print('FAIL:',exc,file=sys.stderr)
        sys.exit(1)
