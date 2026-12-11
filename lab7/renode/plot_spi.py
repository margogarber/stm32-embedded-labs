#!/usr/bin/env python3
"""Lab7: картинки трейсу у вигляді логічного аналізатора з декодером SPI
і графік нахилу: кути, прискорення після усереднення, світлодіоди.
python3 renode/plot_spi.py traces/lab7_spi.vcd traces/lab7_samples.csv traces/
"""
import json
import os
import sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(__file__))
from spi_check import load_vcd  # noqa: E402

ch, t_end = load_vcd(sys.argv[1])
rows = [l.split(',') for l in open(sys.argv[2]).read().splitlines()[1:]]
out = sys.argv[3]
bus = json.load(open(sys.argv[1].replace('.vcd', '_bus.json')))
FR = bus['frames']
SIGN = 'ІА-з41 Гарбєр М.О., Renode 1.16.1, stm32f4_discovery'
LEDS = [('LED_GREEN_PD12', 'PD12 зел. (вліво)', '#2e9e44'), ('LED_ORANGE_PD13', 'PD13 оранж. (вправо)', '#e07b00'),
        ('LED_RED_PD14', 'PD14 черв. (вперед)', '#d02020'), ('LED_BLUE_PD15', 'PD15 син. (назад)', '#2a5bd7')]
SPI = [('MEMS_CS_PE3', 'PE3 CS', '#777777'), ('SPI1_SCK_PA5', 'PA5 SCK', '#555555'),
       ('SPI1_MOSI_PA7', 'PA7 MOSI', '#1f6fb2'), ('SPI1_MISO_PA6', 'PA6 MISO', '#b2621f')]
HALF = 1e9 / 5.25e6 / 2


def steps(edges, t0, t1, init):
    v0 = init
    for t, v in edges:
        if t <= t0:
            v0 = v
    xs, ys = [t0], [v0]
    for t, v in edges:
        if t0 < t < t1:
            xs += [t, t]; ys += [ys[-1], v]
    xs.append(t1); ys.append(ys[-1])
    return xs, ys


def name_frame(f):
    c = f['mosi'][0]
    a = c & 0x3F
    if c & 0x80:
        if a == 0x29:
            x, y, z = [v - 256 if v > 127 else v for v in (f['miso'][1], f['miso'][3], f['miso'][5])]
            return 'R XYZ: X=%d Y=%d Z=%d' % (x, y, z)
        return 'R 0x%02X -> 0x%02X' % (a, f['miso'][1])
    return 'W 0x%02X = 0x%02X' % (a, f['mosi'][1])


def lanes_plot(t0, t1, unit, fname, title, bits=False):
    k = {'ms': 1e6, 'us': 1e3}[unit]
    lanes = SPI
    n = len(lanes)
    fig, ax = plt.subplots(figsize=(13, 1.1 * n + 2.0), dpi=110)
    for i, (name, lab, col) in enumerate(lanes):
        y0 = (n - 1 - i) * 2.0 + 0.6
        xs, ys = steps(ch[name], t0, t1, 1)
        ax.plot([(x - t0) / k for x in xs], [y0 + y for y in ys], color=col, lw=1.2)
        ax.text(-0.01, y0 + 0.5, lab, transform=ax.get_yaxis_transform(), ha='right', va='center', fontsize=9)
    for f in FR:
        if f['stop'] < t0 or f['start'] > t1:
            continue
        c = f['start'] + 1000
        ax.text((f['start'] - t0) / k, n * 2.0 + 0.2, name_frame(f), fontsize=8.5, color='#003366')
        for j, (a, b) in enumerate(zip(f['mosi'], f['miso'])):
            xb = (c + j * 16 * HALF - t0) / k
            xe = (c + (j + 1) * 16 * HALF - t0) / k
            if unit != 'us':
                continue
            for y, v in ((1 * 2.0 + 0.6 - 0.45, a), (0.6 - 0.45, b)):
                ax.add_patch(plt.Rectangle((xb, y), xe - xb, 0.3, fc='#fff3c4', ec='#c8a000', lw=0.6))
                ax.text((xb + xe) / 2, y + 0.15, '%02X' % v, ha='center', va='center', fontsize=7.5)
            if bits:
                for i in range(8):
                    xr = (c + j * 16 * HALF + (2 * i + 1) * HALF - t0) / k
                    ax.axvline(xr, color='#bbbbbb', lw=0.5, ls=':', zorder=0)
                    ax.text(xr, 1 * 2.0 + 0.6 + 1.12, str((a >> (7 - i)) & 1), ha='center', fontsize=7, color='#1f6fb2')
                    ax.text(xr, 0.6 + 1.12, str((b >> (7 - i)) & 1), ha='center', fontsize=7, color='#b2621f')
    ax.set_xlim(0, (t1 - t0) / k)
    ax.set_ylim(-0.1, n * 2.0 + 0.7)
    ax.set_yticks([])
    ax.set_xlabel('час від %.4f с, %s' % (t0 / 1e9, 'мс' if unit == 'ms' else 'мкс'))
    ax.set_title(title, fontsize=11)
    fig.text(0.99, 0.01, SIGN, ha='right', fontsize=7.5, color='#777')
    fig.tight_layout()
    fig.savefig(os.path.join(out, fname))
    plt.close(fig)


def overview():
    t = [float(r[0]) / 1000 for r in rows]
    fig, axs = plt.subplots(3, 1, figsize=(13, 8.5), dpi=110, sharex=True,
                            gridspec_kw={'height_ratios': [1, 1.3, 1]})
    axs[0].plot(t, [float(r[1]) for r in rows], label='pitch (вперед +)', color='#d02020')
    axs[0].plot(t, [float(r[2]) for r in rows], label='roll (вправо +)', color='#e07b00')
    axs[0].set_ylabel('кут, град'); axs[0].legend(loc='upper right', fontsize=8); axs[0].grid(alpha=0.3)
    axs[0].set_title('Lab7: нахил плати в сценарії Renode, прискорення з LIS302DL і світлодіоди', fontsize=11)
    axs[1].plot(t, [int(r[3]) for r in rows], label='ax_mg', color='#2e9e44')
    axs[1].plot(t, [int(r[4]) for r in rows], label='ay_mg', color='#2a5bd7')
    for y, ls in ((300, '--'), (-300, '--'), (200, ':'), (-200, ':')):
        axs[1].axhline(y, color='#888', ls=ls, lw=0.8)
    axs[1].text(0.2, 310, 'поріг увімкнення 300 мг', fontsize=8, color='#555')
    axs[1].text(0.2, 145, 'поріг вимкнення 200 мг', fontsize=8, color='#555')
    axs[1].set_ylabel('мг (середнє за 4)'); axs[1].legend(loc='upper right', fontsize=8); axs[1].grid(alpha=0.3)
    for i, (name, lab, col) in enumerate(LEDS):
        xs, ys = steps(ch[name], 0, t_end, 0)
        y0 = (3 - i) * 1.4
        axs[2].plot([x / 1e9 for x in xs], [y0 + v for v in ys], color=col, lw=1.5)
        axs[2].text(-0.01, y0 + 0.5, lab, transform=axs[2].get_yaxis_transform(), ha='right', va='center', fontsize=8.5)
    axs[2].set_yticks([]); axs[2].set_xlabel('віртуальний час, с'); axs[2].set_xlim(0, t[-1])
    fig.text(0.99, 0.005, SIGN, ha='right', fontsize=7.5, color='#777')
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'lab7_overview.png'))
    plt.close(fig)


overview()
init = [f for f in FR if f['t_log'] < 30e6]
lanes_plot(init[0]['start'] - 3000, init[-1]['stop'] + 3000, 'us', 'lab7_init.png',
           'Ініціалізація LIS302DL: WHO_AM_I, CTRL_REG2, CTRL_REG3, CTRL_REG1 = 0x47, перевірка CTRL_REG1')
f0 = init[0]
lanes_plot(f0['start'] - 800, f0['stop'] + 800, 'us', 'lab7_who_am_i.png',
           'Читання WHO_AM_I: команда 0x8F (R = 1, адреса 0x0F), відповідь 0x3B. Режим 3: біт читається на підйомі SCK', bits=True)
fwd = [f for f in FR if 4.0e9 < f['start'] and f['mosi'][0] == 0xE9][0]
lanes_plot(fwd['start'] - 800, fwd['stop'] + 800, 'us', 'lab7_read_xyz.png',
           'Читання X, Y, Z одним кадром: 0xE9 (R = 1, MS = 1, адреса 0x29) і 5 байтів, плату нахилено вперед на 30 град')
seq = [f for f in FR if 4.0e9 < f['start'] < 4.07e9]
lanes_plot(seq[0]['start'] - 1e6, seq[-1]['stop'] + 9e6, 'ms', 'lab7_poll.png',
           'Опитування кожні 20 мс: кожен сплеск - один кадр CS low з 6 байтами')
print('pictures ->', out)
