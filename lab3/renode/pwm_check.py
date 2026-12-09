#!/usr/bin/env python3
# Частота і шпаруватість кожного каналу з VCD-трейсу.
# Запуск: python3 renode/pwm_check.py traces/lab3_pwm.vcd
import sys

def read_vcd(path):
    scale = 1e-9
    names, edges = {}, {}
    t = 0
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line.startswith('$timescale'):
                unit = line.split()[1]
                scale = {'1ns': 1e-9, '1us': 1e-6, '1ms': 1e-3}[unit]
            elif line.startswith('$var'):
                p = line.split()
                names[p[3]] = p[4]
                edges[p[3]] = []
            elif line.startswith('#'):
                t = int(line[1:])
            elif line[:1] in '01' and line[1:] in names:
                edges[line[1:]].append((t * scale, int(line[0])))
    return names, edges

def measure(ev):
    # прибираємо початковий стан і повтори
    clean = []
    for t, v in ev:
        if clean and clean[-1][1] == v:
            continue
        clean.append((t, v))
    rises = [t for t, v in clean if v == 1]
    falls = [t for t, v in clean if v == 0]
    if len(rises) < 3:
        return None
    # перший період пропускаємо: таймер щойно запустився
    rises = rises[1:]
    periods = [b - a for a, b in zip(rises, rises[1:])]
    highs = []
    for r in rises[:-1]:
        f = next((x for x in falls if x > r), None)
        if f is not None:
            highs.append(f - r)
    T = sum(periods) / len(periods)
    H = sum(highs[:len(periods)]) / len(periods)
    return len(periods), 1 / T, T, H, 100 * H / T

names, edges = read_vcd(sys.argv[1] if len(sys.argv) > 1 else 'traces/lab3_pwm.vcd')
print('%-22s %7s %12s %11s %11s %8s' % ('канал', 'період', 'f, Гц', 'T, мкс', 'tвкл, мкс', 'D, %'))
for k, label in names.items():
    r = measure(edges[k])
    if r is None:
        print('%-22s немає імпульсів' % label)
        continue
    n, f, T, H, D = r
    print('%-22s %7d %12.2f %11.3f %11.3f %8.2f' % (label, n, f, T * 1e6, H * 1e6, D))
