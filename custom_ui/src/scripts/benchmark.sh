#!/usr/bin/env bash
# Sample gnome-shell load once per second. Dev tool; changes no setting.
# Usage: benchmark.sh --scenario idle|openclose --label NAME [--duration SECONDS]
# Output: docs/benchmarks/raw/<date>-<label>-<scenario>.csv (+ .meta.txt), git-ignored.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
scenario=''
label=''
duration=''
while [[ $# -gt 0 ]]; do
    case "$1" in
        --scenario) scenario="${2:?}"; shift 2 ;;
        --label) label="${2:?}"; shift 2 ;;
        --duration) duration="${2:?}"; shift 2 ;;
        *) echo "unknown argument: $1" >&2; exit 2 ;;
    esac
done
[[ "$scenario" == idle || "$scenario" == openclose ]] || { echo '--scenario must be idle or openclose' >&2; exit 2; }
[[ -n "$label" ]] || { echo '--label is required' >&2; exit 2; }
if [[ -z "$duration" ]]; then
    if [[ "$scenario" == idle ]]; then duration=300; else duration=75; fi
fi

out_dir="$root/docs/benchmarks/raw"
mkdir -p "$out_dir"
base="$out_dir/$(date +%Y-%m-%d)-$label-$scenario"
clk="$(getconf CLK_TCK)"

shell_pid="$(pgrep -u "$USER" -x gnome-shell | head -n1)"
xwl_pid="$(pgrep -u "$USER" -x Xwayland | head -n1 || true)"
[[ -n "$shell_pid" ]] || { echo 'gnome-shell not running' >&2; exit 1; }

# Prints "utime+stime" ticks of a pid, or nothing if it is gone.
ticks() {
    local stat rest
    stat="$(cat "/proc/$1/stat" 2>/dev/null)" || return 0
    rest="${stat##*) }"
    read -r -a f <<< "$rest"
    echo $(( f[11] + f[12] ))
}
gpu_freq() {
    local f
    for f in /sys/class/drm/card*/gt_act_freq_mhz; do
        if [[ -r "$f" ]]; then cat "$f"; return; fi
    done
    echo ''
}

{
    echo "date: $(date -Iseconds)"
    echo "gnome-shell: $(gnome-shell --version)"
    echo "scenario: $scenario"
    echo "duration_s: $duration"
    echo "ac_online: $(cat /sys/class/power_supply/*/online 2>/dev/null | paste -sd,)"
    echo "monitors: $(grep -l '^connected' /sys/class/drm/card*-*/status 2>/dev/null | wc -l)"
    if gnome-extensions list --enabled 2>/dev/null | grep -q 'ubuntu-glass@Luma'; then
        echo 'ubuntu-glass: enabled'
    else
        echo 'ubuntu-glass: not enabled'
    fi
    echo "notes: "
} > "$base.meta.txt"

worker=''
cleanup() { if [[ -n "$worker" ]]; then kill "$worker" 2>/dev/null || true; fi; }
trap cleanup EXIT INT TERM

if [[ "$scenario" == openclose ]]; then
    (
        for _ in $(seq 20); do
            gnome-terminal --window -- bash -c 'sleep 2' >/dev/null 2>&1 || true
            sleep 3
        done
    ) &
    worker=$!
fi

echo 't_s,shell_cpu_pct,shell_rss_kb,xwayland_cpu_pct,gpu_freq_mhz' > "$base.csv"
prev_shell="$(ticks "$shell_pid")"
prev_xwl=''
[[ -n "$xwl_pid" ]] && prev_xwl="$(ticks "$xwl_pid")"
prev_t="$(date +%s.%N)"
for t in $(seq "$duration"); do
    sleep 1
    now="$(date +%s.%N)"
    cur_shell="$(ticks "$shell_pid")"
    cpu="$(awk -v a="${cur_shell:-0}" -v b="${prev_shell:-0}" -v c="$clk" -v n="$now" -v p="$prev_t" 'BEGIN{printf "%.1f", (a-b)/c/(n-p)*100}')"
    rss="$(awk '/^VmRSS/{print $2}' "/proc/$shell_pid/status" 2>/dev/null || true)"
    xcpu=''
    if [[ -n "$xwl_pid" ]]; then
        cur_xwl="$(ticks "$xwl_pid")"
        xcpu="$(awk -v a="${cur_xwl:-0}" -v b="${prev_xwl:-0}" -v c="$clk" -v n="$now" -v p="$prev_t" 'BEGIN{printf "%.1f", (a-b)/c/(n-p)*100}')"
        prev_xwl="$cur_xwl"
    fi
    echo "$t,$cpu,$rss,$xcpu,$(gpu_freq)" >> "$base.csv"
    prev_shell="$cur_shell"
    prev_t="$now"
done
cleanup
worker=''
echo "$base.csv"
