"""Matched overhead check after the full campaign, with alternating order."""
import fcntl
import json
import os
import time
from pathlib import Path
from monitor import run, lab, save

lab()
lock = open(f"/run/user/{os.getuid()}/topic6.lock", "a")
fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
base = Path('results/raw') / (time.strftime('%Y%m%dT%H%M%SZ',time.gmtime())+'-overhead')
base.mkdir(parents=True)
config = json.loads(Path('config/default.json').read_text())
config['reference'] = 1
spec = [1,16,6,'random',1,16]
save(base/'plan.json',{'A':spec,'Off':spec})
for i in range(1,5):
    for label in (('A','Off') if i%2 else ('Off','A')):
        run(base/f'{label}-{i}', spec, config, off=label=='Off')
        time.sleep(.5)
(base/'COMPLETE').touch()
print(base)
