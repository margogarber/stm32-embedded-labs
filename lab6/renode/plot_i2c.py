#!/usr/bin/env python3
"""Lab6: картинки трейсу у вигляді логічного аналізатора з декодером I2C.
python3 renode/plot_i2c.py traces/lab6_i2c.vcd traces/
"""
import json
import os
import sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(__file__))
from i2c_check import load_vcd, decode  # noqa: E402

NOTES = ['C4', 'C5', 'D5', 'E5', 'F5', 'G5', 'A5', 'B5', 'C6', 'D6', 'E6', 'F6', 'G6', 'A6', 'B6', 'C7']
ch, t_end = load_vcd(sys.argv[1])
out = sys.argv[2]
bus = json.load(open(sys.argv[1].replace('.vcd', '_bus.json')))
LANES = [('LED_GREEN_PD12', 'PD12 LED зел.', '#2e9e44'), ('LED_ORANGE_PD13', 'PD13 LED оранж.', '#e07b00'),
         ('LED_RED_PD14', 'PD14 LED черв.', '#d02020'), ('LED_BLUE_PD15', 'PD15 LED син.', '#2a5bd7'),
         ('AUDIO_RST_PD4', 'PD4 RESET CS43L22', '#777777'),
         ('I2C1_SCL_PB6', 'PB6 I2C1 SCL', '#555555'), ('I2C1_SDA_PB9', 'PB9 I2C1 SDA', '#555555'),
         ('CS43L22_BEEP_model', 'BEEP (модель)', '#8e44ad')]
DEC = decode(ch['I2C1_SCL_PB6'], ch['I2C1_SDA_PB9'])
BIT = 10e3


def steps(edges, t0, t1):
    v0 = 1 if not edges else (1 - edges[0][1])
    for t, v in edges:
        if t <= t0:
            v0 = v
    xs, ys = [t0], [v0]
    for t, v in edges:
        if t0 < t < t1:
            xs += [t, t]; ys += [ys[-1], v]
    xs.append(t1); ys.append(ys[-1])
    return xs, ys


def describe(d):
    b = [x for x, _ in d['bytes']]
    if d['restart']:
        return 'R 0x%02X = 0x%02X' % (b[1], b[3])
    s = 'W 0x%02X = 0x%02X' % (b[1], b[2])
    if b[1] == 0x1C:
        s += ' (%s)' % NOTES[b[2] >> 4]
    if b[1] == 0x1E:
        s += ' (beep %s)' % ('on' if b[2] >> 6 == 3 else 'off')
    return s


def plot(t0, t1, unit, fname, title, bits=None, lanes=None, rel=False):
    k = {'s': 1e9, 'ms': 1e6, 'us': 1e3}[unit]
    org = t0 if rel else 0.0
    lanes = lanes or LANES
    fig, ax = plt.subplots(figsize=(13, 0.8 * len(lanes) + 1.6), dpi=110)
    n = len(lanes)
    ysda = None
    for i, (name, lab, col) in enumerate(lanes):
        y0 = (n - 1 - i) * 1.6
        xs, ys = steps(ch[name], t0, t1)
        ax.plot([(x - org) / k for x in xs], [y0 + 0.9 * y for y in ys], color=col, lw=1.1)
        ax.text((t0 - org) / k - (t1 - t0) / k * 0.01, y0 + 0.45, lab, ha='right', va='center', fontsize=9)
        if name == 'I2C1_SDA_PB9':
            ysda = y0
    # смужки декодера під SDA
    for d in DEC:
        if d['stop'] < t0 or d['start'] > t1:
            continue
        w = (d['stop'] - d['start']) / k
        ax.add_patch(plt.Rectangle(((d['start'] - org) / k, ysda - 0.6), w, 0.42, fc='#f3e7a5', ec='#b49b2a', lw=0.6))
        mid = (d['start'] + d['stop']) / 2
        if t0 < mid < t1 and ((d['stop'] - d['start']) / (t1 - t0) > 0.04 or bits):
            ax.text((mid - org) / k, ysda - 0.39, describe(d), ha='center', va='center',
                    fontsize=8, family='monospace')
    if bits:
        for tb, txt, col in bits:
            ax.text((tb - org) / k, ysda + 2.75, txt, ha='center', fontsize=7.5, color=col, family='monospace')
    ax.set_xlim((t0 - org) / k - (t1 - t0) / k * 0.15, (t1 - org) / k)
    ax.set_ylim(-0.8, n * 1.6 + 0.5)
    ax.set_yticks([])
    for s in ('left', 'right', 'top'):
        ax.spines[s].set_visible(False)
    un = {'s': 'с', 'ms': 'мс', 'us': 'мкс'}[unit]
    if rel:
        ax.set_xlabel(('час, %s, від t = %.6f с' % (un, t0 / 1e9)).replace('.', ','))
    else:
        ax.set_xlabel('час, %s' % un)
    ax.set_title(title, fontsize=11, loc='left')
    ax.grid(axis='x', color='#eeeeee')
    fig.text(0.99, 0.01, 'Renode 1.16.1, stm32f4_discovery, I2C1 100 кГц, CS43L22 0x94 | ІА-з41 Гарбєр М.О., варіант 4',
             ha='right', fontsize=7.5, color='#777')
    fig.tight_layout()
    fig.savefig(os.path.join(out, fname))
    plt.close(fig)
    print(fname)


def bit_labels(d):
    """підписи бітів над SCL для однієї транзакції: S, біти, A/N, Sr, P"""
    rises = [t for t, v in ch['I2C1_SCL_PB6'] if v == 1 and d['start'] < t < d['stop']]
    lab = [(d['start'], 'S', '#c0392b')]
    r = 0
    for j, (b, ack) in enumerate(d['bytes']):
        if j in d['restart']:
            lab.append((rises[r] + 2500, 'Sr', '#c0392b')); r += 1
        for i in range(8):
            lab.append((rises[r], str((b >> (7 - i)) & 1), '#333')); r += 1
        lab.append((rises[r], 'A' if ack else 'N', '#1e8449' if ack else '#c0392b')); r += 1
    lab.append((d['stop'], 'P', '#c0392b'))
    return lab


I2C_ONLY = LANES[5:7]
plot(0, t_end, 's', 'lab6_overview.png',
     'Lab6: увесь прогін. 16 нот гами, мелодія тричі, далі кодек вимкнено')
# ініціалізація кодека
plot(5.0e6, 19.5e6, 'ms', 'lab6_init.png', rel=False, title=
     'Після RESET (PD4 = 1): читання ID, обов\'язкова послідовність і налаштування CS43L22, 22 транзакції')
rd = [d for d in DEC if d['restart']][0]
plot(rd['start'] - 20e3, rd['stop'] + 20e3, 'us', 'lab6_read_id.png',
     'Читання регістра 0x01: START, 0x94, 0x01, повторний START, 0x95, відповідь 0xE3 з NACK, STOP',
     bits=bit_labels(rd), lanes=I2C_ONLY, rel=True)
w = [d for d in DEC if not d['restart'] and d['bytes'][1][0] == 0x1C and d['bytes'][2][0] == 0x50][0]
plot(w['start'] - 20e3, w['stop'] + 20e3, 'us', 'lab6_write_reg.png',
     'Запис 0x50 у регістр 0x1C (нота G5): START, 0x94 = адреса 0x4A + W, 0x1C, 0x50, кожен байт з ACK, STOP',
     bits=bit_labels(w), lanes=I2C_ONLY, rel=True)
# одна нота мелодії: три записи
tr = bus['transactions']
idx = [i for i, p in enumerate(tr) if p['wr'][:2] == [0x1C, 0x50] and p['start'] > 5e9][0]
a, b = tr[idx]['start'], tr[idx + 2]['stop']
plot(a - 3e6, b + 45e6, 'ms', 'lab6_note.png', rel=True, title=
     'Одна нота мелодії (G5, чверть 300 мс): 0x1C = 0x50, 0x1E = 0xC0 вмикає beep, через 260 мс 0x1E = 0x00')
plot(a - 50e3, tr[idx + 1]['stop'] + 50e3, 'us', 'lab6_note_start.png',
     'Початок ноти: два записи підряд, між ними 20 мкс вільної шини', lanes=LANES[1:2] + I2C_ONLY + LANES[7:], rel=True)
