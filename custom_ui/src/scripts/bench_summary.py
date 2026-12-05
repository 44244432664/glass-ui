"""Summarise a benchmark CSV as a Markdown table. Usage: bench_summary.py FILE.csv [BASELINE.csv]

Per numeric column: count, median, p95 (nearest rank), max, mean. With a baseline file it adds
the change of the median in percent and marks changes above +10 % with **.
"""
import csv
import math
import statistics
import sys

COLUMNS = ['shell_cpu_pct', 'shell_rss_kb', 'xwayland_cpu_pct', 'gpu_freq_mhz']


def load(path):
    values = {c: [] for c in COLUMNS}
    with open(path, newline='') as f:
        for row in csv.DictReader(f):
            for c in COLUMNS:
                try:
                    values[c].append(float(row[c]))
                except (TypeError, ValueError):
                    pass
    return values


def p95(sorted_values):
    rank = math.ceil(0.95 * len(sorted_values))
    return sorted_values[rank - 1]


def stats(values):
    if not values:
        return None
    s = sorted(values)
    return {'n': len(s), 'median': statistics.median(s), 'p95': p95(s), 'max': s[-1], 'mean': statistics.fmean(s)}


def main():
    if len(sys.argv) not in (2, 3):
        print(__doc__)
        return 2
    cur = load(sys.argv[1])
    base = load(sys.argv[2]) if len(sys.argv) == 3 else None
    head = '| Column | n | median | p95 | max | mean |'
    sep = '|---|---|---|---|---|---|'
    if base:
        head += ' Δ median % |'
        sep += '---|'
    print(head)
    print(sep)
    for c in COLUMNS:
        s = stats(cur[c])
        if not s:
            print(f'| {c} | 0 | - | - | - | - |' + (' - |' if base else ''))
            continue
        line = f"| {c} | {s['n']} | {s['median']:.1f} | {s['p95']:.1f} | {s['max']:.1f} | {s['mean']:.1f} |"
        if base:
            b = stats(base[c])
            if b and b['median']:
                delta = (s['median'] - b['median']) / b['median'] * 100
                line += f" {delta:+.1f}{' **' if delta > 10 else ''} |"
            else:
                line += ' - |'
        print(line)
    return 0


sys.exit(main())
