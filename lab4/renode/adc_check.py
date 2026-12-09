#!/usr/bin/env python3
"""Lab4: зведення журналу traces/lab4_adc_log.csv і шпаруватості з VCD.
Запуск з теки lab4:  python3 renode/adc_check.py traces/lab4_adc_log.csv traces/lab4_leds.vcd
"""
import csv, sys

def load_csv(path):
    with open(path) as f:
        return [{k: float(v) for k, v in r.items()} for r in csv.DictReader(f)]

def load_vcd(path):
    ids, ev = {}, []
    t = 0
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line.startswith('$var'):
                p = line.split(); ids[p[3]] = p[4]
            elif line.startswith('#'):
                t = int(line[1:])
            elif line[:1] in '01' and line[1:] in ids:
                ev.append((t, ids[line[1:]], int(line[0])))
    return ev

def duty_at(ev, name, t0_ns, t1_ns):
    """Частка часу з 1 на інтервалі [t0, t1)."""
    level, last, on = 0, t0_ns, 0
    for t, n, v in ev:
        if n != name:
            continue
        if t <= t0_ns:
            level = v; continue
        if t >= t1_ns:
            break
        if level: on += t - last
        level, last = v, t
    if level: on += t1_ns - last
    return 100.0 * on / (t1_ns - t0_ns)

def main():
    rows = load_csv(sys.argv[1])
    ev = load_vcd(sys.argv[2]) if len(sys.argv) > 2 else []

    # 1) стала напруга 1,237 В на PA1: перша секунда, перший запис пропускаємо
    a = [r for r in rows if 20 < r['t_ms'] <= 1000]
    raw = [r['raw_avg1'] for r in a]
    mv = [r['mv1'] for r in a]
    print('PA1 = 1,237 В, %d серій по 128 вимірювань (%d перетворень)' % (len(a), 128 * len(a)))
    print('  середній код:   %.2f (серії від %d до %d)' % (sum(raw) / len(raw), min(raw), max(raw)))
    print('  разові коди:    від %d до %d' % (min(r['raw_min1'] for r in a), max(r['raw_max1'] for r in a)))
    print('  напруга, мВ:    %.1f (серії від %d до %d)' % (sum(mv) / len(mv), min(mv), max(mv)))
    print('  VDDA, мВ:       %d, VREFINT код %d' % (a[-1]['vdda_mv'], a[-1]['vref_raw']))
    print('  CCR1:           %d з 1000' % a[-1]['ccr1'])
    print()

    # 2) 13 положень по 0,4 с: останній запис кожного положення
    print('положення  Uset1  код1   U1,мВ  CCR1 D1,%%  | Uset2  код2   U2,мВ  CCR2 D2,%%  | Uset3  код3   U3,мВ  CCR3 D3,%%')
    for k in range(13):
        t_end = 1000 + 400 * (k + 1)
        r = min(rows, key=lambda x: abs(x['t_ms'] - t_end))
        line = '%5d     ' % k
        for i, led in ((1, 'LED_GREEN_PD12_POT1'), (2, 'LED_ORANGE_PD13_POT2'), (3, 'LED_RED_PD14_POT3')):
            d = duty_at(ev, led, int((t_end - 100) * 1e6), int(t_end * 1e6)) if ev else float('nan')
            line += '%5.2f %5d %7d %5d %6.1f  | ' % (r['u_set%d' % i], r['raw_avg%d' % i], r['mv%d' % i], r['ccr%d' % i], d)
        print(line.rstrip(' |'))
    print()

    # 3) похибка напруги по всіх записах, де установка не змінювалась хоча б 40 мс
    err = []
    for p, r in zip(rows, rows[1:]):
        for i in (1, 2, 3):
            if abs(p['u_set%d' % i] - r['u_set%d' % i]) < 1e-9 and r['u_set%d' % i] > 0.01 and r['u_set%d' % i] < 2.99:
                err.append(r['mv%d' % i] - 1000 * r['u_set%d' % i])
    print('похибка U - Uset по %d значеннях: від %+.1f до %+.1f мВ, середня %+.2f мВ' %
          (len(err), min(err), max(err), sum(err) / len(err)))


if __name__ == '__main__':
    main()
