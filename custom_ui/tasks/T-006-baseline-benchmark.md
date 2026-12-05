---
id: T-006
title: Benchmark script and baseline numbers
plan: P-00
status: review
depends_on: [T-002, T-003]
---

# T-006: Benchmark script and baseline numbers

## What
Measure the stock desktop (no extension of ours) so every later phase can be compared
against it (rule 05 §4–5). Without installing anything, sample at 1 Hz: gnome-shell CPU %,
gnome-shell RSS, Xwayland CPU %, and Intel GPU frequency (a proxy for GPU busyness).
Two scenarios: **idle** (5 min, hands off) and **openclose** (20 terminal windows opened
and closed). Frame-time numbers need Sysprof or intel_gpu_top (apt installs). They are
**not** part of this task. Offer them in the final handoff only.

## Before you start
- Read `AGENT/rules/05-performance.md` (all), `tasks/README.md`.
- Confirm the sysfs counter is readable: `cat /sys/class/drm/card*/gt_act_freq_mhz`.

## Steps
1. Create `src/scripts/benchmark.sh` (executable). Requirements:
   - Usage: `benchmark.sh --scenario idle|openclose --label NAME [--duration SECONDS]`
     (default duration: 300 for idle, 75 for openclose).
   - Output: `docs/benchmarks/raw/<YYYY-MM-DD>-<label>-<scenario>.csv` (git-ignored dir;
     create it) and a sibling `.meta.txt` file.
   - CSV header: `t_s,shell_cpu_pct,shell_rss_kb,xwayland_cpu_pct,gpu_freq_mhz`.
   - Find PIDs: `pgrep -u "$USER" -x gnome-shell | head -n1` and `pgrep -u "$USER" -x Xwayland | head -n1`
     (Xwayland may be absent; write empty values then).
   - CPU %: read `/proc/<pid>/stat`, strip everything up to the last `) ` (the process name can
     contain spaces), then fields 12 and 13 of the rest are utime and stime (fields 14/15
     of the full line). `cpu_pct = (delta_ticks / CLK_TCK) / delta_seconds * 100`, with
     `CLK_TCK=$(getconf CLK_TCK)`. Sample once per second with `sleep 1` (fine in a dev script).
   - RSS: `VmRSS` line of `/proc/<pid>/status`.
   - GPU: first readable `/sys/class/drm/card*/gt_act_freq_mhz`; empty if none.
   - `openclose`: in the background, 20 times: `gnome-terminal --window -- bash -c 'sleep 2'`
     then `sleep 3`. Wait for the loop before exiting. Kill the loop on Ctrl+C (`trap`).
   - `.meta.txt`: date/time, `gnome-shell --version`, scenario, duration, AC online
     (`/sys/class/power_supply/*/online`), connected monitors
     (`grep -l '^connected' /sys/class/drm/card*-*/status`), our extension installed yes/no,
     and a free-text line `notes:` for the user.
2. Create `src/scripts/bench_summary.py` (stdlib only, run with `.venv/bin/python3 -I`):
   - Usage: `bench_summary.py FILE.csv [BASELINE.csv]`.
   - For each numeric column: count, median, p95 (nearest-rank on the sorted values), max, mean.
   - With a baseline file: add a column `Δ median %` and flag `> +10 %` with `**`.
   - Print a Markdown table to stdout.
3. Run `bash src/scripts/check.sh` (shellcheck + eslint must pass). Add a Python syntax
   check by running `.venv/bin/python3 -I -m py_compile src/scripts/bench_summary.py`.
4. Dry run (short, safe): `bash src/scripts/benchmark.sh --scenario idle --label smoke --duration 10`
   then summarise it. Delete the smoke files afterwards.
5. Run the real baseline now (no prompt). Note in the `.meta.txt` that conditions were
   whatever the desktop was doing (apps open, AC or battery). The final handoff tells the user
   they may re-run it on a quiet desktop. The openclose run opens 20 terminal windows:
   ```bash
   bash src/scripts/benchmark.sh --scenario idle --label baseline
   bash src/scripts/benchmark.sh --scenario openclose --label baseline
   ```
6. Write `docs/benchmarks/<YYYY-MM-DD>-baseline.md`:
   - Conditions (from the `.meta.txt` files, plus the user's notes).
   - The two summary tables from `bench_summary.py`.
   - "Limitations": no frame times (no Sysprof / intel_gpu_top); GPU frequency is only a
     proxy; 1 Hz sampling misses short spikes.
   - "How to reproduce": the commands above.
7. Do not ask now. Add to the final handoff a one-line offer: "Frame-time measurement needs `sudo apt install sysprof` or `intel-gpu-tools`, which you would run yourself."
   Record the answer in the Log.

## Files allowed to change
- `src/scripts/benchmark.sh` (new)
- `src/scripts/bench_summary.py` (new)
- `docs/benchmarks/<YYYY-MM-DD>-baseline.md` (new)
- `docs/benchmarks/raw/*` (git-ignored)

## Acceptance
- [ ] `bash src/scripts/check.sh` passes (shellcheck covers `benchmark.sh`)
- [ ] Smoke run produced a 10-row CSV with plausible values (CPU 0–100 %, RSS > 100000 kB)
- [ ] Baseline idle and openclose CSVs exist, each with ≥ 90 % of the expected rows
- [ ] `docs/benchmarks/<date>-baseline.md` has conditions, two tables, limitations, reproduce steps
- [ ] No package installed; no setting changed

## Rollback
Delete the two scripts and the benchmark files. Nothing else changed.

## Log
<!-- implementer appends: date, what was done, decisions, problems -->
2026-12-03: Wrote benchmark.sh and bench_summary.py. 10 s smoke run OK, deleted. Baselines: idle 300 rows, open/close 75 rows. Desktop was busy (video wallpaper, Chrome); recorded in docs/benchmarks/2026-12-03-baseline.md. No frame times (tools missing). Frame-time tools offered in handoff.

## Report
**Verified:** see Log (commands run and output checked).
**Not verified / needs the user:** nothing visual in this task. Awaiting reviewer sign-off (not self-signed).
