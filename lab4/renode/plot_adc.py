#!/usr/bin/env python3
"""Lab4: графіки з журналу ADC і VCD світлодіодів.
python3 renode/plot_adc.py traces/lab4_adc_log.csv traces/lab4_leds.vcd traces/
"""
import sys, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(__file__))
from adc_check import load_csv, load_vcd, duty_at  # noqa: E402

rows = load_csv(sys.argv[1]); ev = load_vcd(sys.argv[2]); out = sys.argv[3]
t = [r['t_ms'] / 1000 for r in rows]
cols = [('#2ca02c', 'PA1 → зелений PD12'), ('#ff7f0e', 'PA2 → оранжевий PD13'), ('#d62728', 'PA3 → червоний PD14')]
leds = ['LED_GREEN_PD12_POT1', 'LED_ORANGE_PD13_POT2', 'LED_RED_PD14_POT3']

fig, ax = plt.subplots(2, 1, figsize=(11, 7), sharex=True)
for i, (c, lab) in enumerate(cols, 1):
    ax[0].plot(t, [r['u_set%d' % i] for r in rows], color=c, lw=4, alpha=0.25)
    ax[0].plot(t, [r['volts%d' % i] for r in rows], color=c, lw=1.2, label=lab)
ax[0].set_ylabel('U, В'); ax[0].set_ylim(-0.1, 3.15); ax[0].grid(alpha=0.3)
ax[0].legend(loc='upper left', fontsize=9)
ax[0].set_title('Напруга: задана в моделі (широка лінія) і обчислена прошивкою (тонка)', fontsize=10)
tend = rows[-1]['t_ms']
grid = [x * 10.0 for x in range(2, int(tend / 10))]
for led, (c, lab) in zip(leds, cols):
    d = [duty_at(ev, led, int((g - 10) * 1e6), int(g * 1e6)) for g in grid]
    ax[1].plot([g / 1000 for g in grid], d, color=c, lw=1.2, label=lab)
ax[1].set_ylabel('шпаруватість LED, %'); ax[1].set_xlabel('віртуальний час, с')
ax[1].set_ylim(-3, 103); ax[1].grid(alpha=0.3)
ax[1].annotate('модель Renode: CCR1 = 0 записано під час\nімпульсу, вихід лишився в 1 (на платі буде 0 %)',
               xy=(1.2, 98), xytext=(1.55, 88), fontsize=8, color='#2ca02c',
               arrowprops=dict(arrowstyle='->', color='#2ca02c'))
ax[1].set_title('Шпаруватість ШІМ на PD12–PD14 за трейсом (вікно 10 мс)', fontsize=10)
fig.text(0.01, 0.005, 'Lab4, ІА-з41 Гарбєр М.О., Renode 1.16.1 stm32f4_discovery', fontsize=8, color='gray')
fig.tight_layout(); fig.savefig(os.path.join(out, 'lab4_adc_overview.png'), dpi=110)

# крупно: 22 мс у положенні 3 (PA1 0,75 В, PA2 2,25 В, PA3 1,5 В)
t0 = 2300.0
fig, ax = plt.subplots(figsize=(11, 4))
names = leds + ['LED_BLUE_PD15_MEAS']
labels = ['PD12 зелений', 'PD13 оранжевий', 'PD14 червоний', 'PD15 синій (серія вимірювань)']
colors = [c for c, _ in cols] + ['#1f77b4']
for k, (n, lab, c) in enumerate(zip(names, labels, colors)):
    lvl, xs, ys = 0, [t0], []
    for tt, nn, v in ev:
        if nn != n: continue
        ms = tt / 1e6
        if ms <= t0: lvl = v; continue
        if ms > t0 + 22: break
        xs.append(ms); ys.append(lvl); lvl = v
    ys.append(lvl); xs.append(t0 + 22)
    y0 = (3 - k) * 1.5
    ax.step(xs, [y0 + y for y in ys + [ys[-1]]][:len(xs)], where='post', color=c)
    ax.text(t0 - 0.05, y0 + 0.4, lab, ha='right', fontsize=9)
ax.set_yticks([]); ax.set_xlim(t0, t0 + 22); ax.set_xlabel('віртуальний час, мс')
ax.set_title('ШІМ 1 кГц: PA1 0,75 В → 25 %, PA2 2,25 В → 75 %, PA3 1,5 В → 50 %', fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(out, 'lab4_pwm_zoom.png'), dpi=110, bbox_inches='tight')
print('PNG готові')
