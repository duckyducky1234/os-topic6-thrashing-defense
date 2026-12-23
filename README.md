# Memory-Pressure Adversary and Thrashing Defense

Operating Systems · Topic 6 · Memory management

Use the existing **os-topic6-vm** only for workloads. This is a synthetic paging experiment. It deliberately limits a project service to 64 MiB of memory on a much larger guest. No cloud resource creation, administrator-level workload or kernel tuning is required.

## Reproduce on Ubuntu 24.04

Open a normal SSH login as a non-root user. Extract the package into a new empty directory. Work from its root. Check that the designated VM has cgroup v2 with CPU, memory and pids delegated to the systemd user manager, memory PSI, a swap file with over 512 MiB free, at least 900 MiB available RAM and over 1 GiB free disk. The supplied disk name is sda. Check lsblk before changing the device field in config/default.json. If the environment differs, stop and inspect it.

~~~bash
bash scripts/setup.sh
make build
make test
make probe
make demo
make benchmark
make report
~~~

Setup checks system packages, requests apt only when required and installs Matplotlib in a project virtual environment. The controller, sampler and tests otherwise use only GCC, Python's standard library and Linux tools. Never run make with sudo. The test target is the single functional and negative suite. Probe repeats it before measuring a low-demand random control. Confirm SUITE PASS, a valid threshold file and cleanup=true. Demo and benchmark repeat the suite before ramping. Run them sequentially. A full benchmark takes several minutes.

For evidence-only replay, set up Python with requirements.txt and run the two analysis scripts with the completed benchmark directory as their argument. No SSH or new workload is needed for this mode. The report target regenerates the analysis tables, figures and diagrams. The submitted interpretation in docs/report.md describes the frozen reference run.

## Demo narrative

1. Show config/experiments.json and docs/safety.md. Explain why a 64 MiB charge limit can trigger paging without filling the guest.
2. Use make demo. In the new results/raw directory compare B-1 and C-1. Display samples.csv, service.log and meta.json. B has high occupancy and little turnover. Look for simultaneous faults, refaults, disk reads, swap-ins and lost throughput in C.
3. In D_defense-1 inspect events.jsonl alongside the worker CSV. Locate reduction, quiet confirmation, restoration and the final phase. Discuss the smaller address range and observe cleanup. For the paired control use D-1 in the full campaign.
4. Show results/processed, results/charts and docs/oral_defense.md. Pick a negative test and explain its expected failure.

## Commands and evidence

- Protected legacy interface, from the repository root, uses python3 scripts/step8.py 2 128 15 phased 1 128. The original argument order is workers, MiB per worker, seconds, mode, stride in pages and working MiB. The single-worker binary omits the worker count. Use the wrapper for isolation.
- After the safety suite, python3 scripts/run_experiments.py benchmark --interval 1 sets sampling seconds. Measuring at another interval changes confirmation delay. The published thresholds were assessed at one second.
- make report RUN=results/raw/20261222T113625Z-benchmark-8b0b8 selects the recorded campaign. The default selects the newest completed benchmark. Never merge the interrupted pilot into the evaluation.
- make clean removes only the two build outputs. Raw runs, historical results, logs and documentation survive. Earlier source versions are retained on the original VM and never selected by make build.
- If the user bus or controls are missing, log in directly over SSH and inspect systemctl --user status and /sys/fs/cgroup/cgroup.controllers. Do not bypass checks. On sampling failure, inspect service.log and meta.json. For missing charts, check .venv/bin/python and the campaign COMPLETE marker. Consult docs/safety.md for interruption and recovery.

Read PROGRESS.md and docs/compliance.md for evidence and remaining live course requirements. See docs/metrics.md for units and docs/experiment_design.md for the protocol.


## Verify the frozen submission

From the extracted root run python3 tests/verify_evidence.py before changing source. It checks measured-source digests, group exit records, rates, action sequences, classification against independent swap and disk windows, chart counts and reproduction logs. The check only reads files. The recorded dependency versions are in logs/python-versions.txt.

For the optional additional overhead study, first pass make test and make probe on the designated VM. Then run python3 scripts/paired_overhead.py and pass its printed directory to python3 scripts/analyze_results.py. It alternates four monitored and four unmonitored runs. Only progress and supervisor CPU time matter here. Its reference value of one intentionally suppresses meaningful detection scoring. Exclude this directory from detector evaluation.

The initial pilot stopped after the original pressure predicate missed case C. Its Python detector and defaults are retained alongside its raw files for review. This is the only intentionally incomplete campaign. Raw samples can contain blanks for unavailable counters. A disabled monitor leaves an empty samples.csv and still records a service log and cleanup metadata. Transient handshake markers and unneeded historical program versions stay on the original VM outside the submission.
