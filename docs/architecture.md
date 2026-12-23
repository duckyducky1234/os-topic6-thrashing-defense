# System architecture

![Control and data paths](architecture.png)

The outer Python process creates a private directory and a uniquely named systemd user service. The inner Python process verifies its own cgroup, announces the path and waits for release. The supervisor checks the path and limits, takes the first snapshot, and signals readiness. The inner process replaces itself with the C controller. The controller validates the entire request before forking children and executing the worker binary.

Workers publish independent append-only CSV streams. This avoids mixing concurrent writes and keeps the loop independent of supervisor scheduling. A reduction flag is visible only to cooperating workers told the run directory. The worker applies a new range after a progress flush. Existing pages remain eligible for kernel reclamation. No page contents are discarded deliberately.

![Decision flow](flow.png)

The supervisor samples at nominal one-second intervals. Two consecutive confirmations enter THRASHING. With defense enabled the policy writes a flag. Two quiet samples clear the alarm, with a minimum four-second hold and a three-second post-release cooldown. The controller and systemd enforce independent timeouts. The supervisor verifies that the group is empty before proceeding.

## Interface ownership

| Component | Responsibility | Persistent evidence |
|---|---|---|
| src/controller.c | Validate aggregate request, fork, set resource limits, exec and reap | service.log |
| src/workload.c | Allocate and initialize pages, select addresses, update progress and obey range request | worker-PID.csv, service.log |
| scripts/step8.py | Legacy protected launcher and regressions | logs/audit-step8-aeoxsxS3.log |
| scripts/monitor.py and metrics.py | Supervise service, sample OS counters and align progress | samples.csv, meta.json |
| scripts/detector.py and mitigation.py | Compute state, request reduction and restore | events.jsonl |
| scripts/run_experiments.py | Calibrate, ramp, order trials and record settings | plan.json, thresholds.json |
| scripts/analyze_results.py and plot_results.py | Summarize measured results and draw ten graphics | results/processed, results/charts |

