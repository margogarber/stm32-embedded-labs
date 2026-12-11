#!/usr/bin/env python3
"""Lab7: кадри відео симуляції з traces/lab7_spi.vcd, lab7_spi_bus.json і lab7_samples.csv.
25 кадр/с у темпі віртуального часу.
Ліворуч плата зі світлодіодами і «рівень» з кульками, яка показує нахил.
Праворуч значення з датчика і декодер SPI1 (останні кадри).
python3 renode/make_video.py traces/lab7_spi.vcd traces/lab7_samples.csv /tmp/frames [start stop]
ffmpeg -framerate 25 -i /tmp/frames/f%04d.png -c:v libx264 -pix_fmt yuv420p lab7.mp4
"""
import bisect
import json
import math
import os
import sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle
sys.path.insert(0, os.path.dirname(__file__))
from spi_check import load_vcd  # noqa: E402

STEP = 40e6
ch, _ = load_vcd(sys.argv[1])
bus = json.load(open(sys.argv[1].replace('.vcd', '_bus.json')))
rows = [[float(x) for x in l.split(',')] for l in open(sys.argv[2]).read().splitlines()[1:]]
fdir = sys.argv[3]
os.makedirs(fdir, exist_ok=True)
FR = bus['frames']
FR_STOP = [f['stop'] for f in FR]
ROW_T = [r[0] * 1e6 for r in rows]
LEDS = ['LED_GREEN_PD12', 'LED_ORANGE_PD13', 'LED_RED_PD14', 'LED_BLUE_PD15']
RGB = [(0.18, 0.90, 0.30), (1.0, 0.55, 0.10), (0.95, 0.15, 0.15), (0.20, 0.45, 1.0)]
LED_T = {n: [t for t, _ in ch[n]] for n in LEDS}
BG = '#1b1c20'
T_END = rows[-1][0] * 1e6


def level(name, t):
    i = bisect.bisect_right(LED_T[name], t)
    return ch[name][i - 1][1] if i else 0


def mix(rgb, k):
    base = (0.22, 0.20, 0.18)
    return tuple(b + (c - b) * k for b, c in zip(base, rgb))


def s8(v):
    return v - 256 if v > 127 else v


def fr_text(f):
    c = f['mosi'][0]
    raw = ' '.join('%02X' % b for b in f['mosi']) + ' / ' + ' '.join('%02X' % b for b in f['miso'][1:])
    if c & 0x80 and (c & 0x3F) == 0x29:
        x, y, z = s8(f['miso'][1]), s8(f['miso'][3]), s8(f['miso'][5])
        return raw, 'X=%4d Y=%4d Z=%4d' % (x, y, z)
    if c & 0x80:
        return raw, 'reg 0x%02X -> 0x%02X' % (c & 0x3F, f['miso'][1])
    return raw, 'reg 0x%02X = 0x%02X' % (c & 0x3F, f['mosi'][1])


def frame(i):
    t = i * STEP
    k = max(0, bisect.bisect_right(ROW_T, t) - 1)
    _, pitch, roll, ax_mg, ay_mg, az_mg, tilt = rows[k]
    fig = plt.figure(figsize=(9.6, 5.4), dpi=100)
    fig.patch.set_facecolor(BG)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 960); ax.set_ylim(540, 0); ax.axis('off')
    ax.text(24, 28, 'Lab7 «Communication interfaces (SPI)» — STM32F407VG + LIS302DL', color='#e8e8e8', fontsize=14, va='center')
    ax.text(24, 52, 'Renode 1.16.1 (stm32f4_discovery), SPI1 PA5/PA6/PA7 5,25 МГц, режим 3, CS PE3, опитування 50 разів/с',
            color='#9a9a9a', fontsize=9, va='center')
    # плата: світлодіоди там, де вони стоять на Discovery
    ax.add_patch(FancyBboxPatch((30, 85), 320, 265, boxstyle='round,pad=0,rounding_size=14', fc='#0f4a2c', ec='#3a8a52', lw=2))
    ax.add_patch(Rectangle((160, 195), 40, 40, fc='#222', ec='#333'))
    ax.text(180, 215, 'LIS\n302DL', color='#999', fontsize=6.5, ha='center', va='center')
    pos = [(95, 215, 'LD4 вліво'), (180, 125, 'LD3 вправо'), (265, 215, 'LD5 вперед'), (180, 300, 'LD6 назад')]
    for (x, y, lab), rgb, name in zip(pos, RGB, LEDS):
        on = level(name, t)
        if on:
            ax.add_patch(Circle((x, y), 30, fc=rgb, alpha=0.22, ec='none'))
        ax.add_patch(Circle((x, y), 15, fc=mix(rgb, 1.0 if on else 0.0), ec='#444'))
        ax.text(x, y + 29, lab, color='#cfcfcf', fontsize=7.5, ha='center')
    # «рівень»: кулька котиться в бік нахилу. Вгору - вперед (-Y), вправо - вправо (-X)
    cx, cy, R = 270, 430, 44
    ax.add_patch(Circle((cx, cy), R, fc='#111', ec='#666', lw=1.5))
    ax.add_patch(Circle((cx, cy), R * 300 / 600, fc='none', ec='#555', lw=0.8, ls='--'))
    ax.plot([cx - R, cx + R], [cy, cy], color='#333', lw=0.8); ax.plot([cx, cx], [cy - R, cy + R], color='#333', lw=0.8)
    bx = cx + max(-1, min(1, -ax_mg / 600.0)) * R
    by = cy - max(-1, min(1, -ay_mg / 600.0)) * R
    ax.add_patch(Circle((bx, by), 8, fc='#f0d060', ec='none'))
    ax.text(cx, cy - R - 8, 'вперед', color='#888', fontsize=7.5, ha='center')
    ax.text(cx, cy + R + 14, 'назад', color='#888', fontsize=7.5, ha='center')
    ax.text(cx - R - 6, cy + 3, 'вліво', color='#888', fontsize=7.5, ha='right')
    ax.text(cx + R + 6, cy + 3, 'вправо', color='#888', fontsize=7.5, ha='left')
    ax.text(30, 395, 'кут у сценарії:', color='#bdbdbd', fontsize=9)
    ax.text(30, 420, 'pitch %+5.1f°' % pitch, color='#f0d060', fontsize=10, family='monospace')
    ax.text(30, 442, 'roll  %+5.1f°' % roll, color='#f0d060', fontsize=10, family='monospace')
    # значення прошивки
    ax.text(380, 100, 'Прошивка (середнє за 4 вимірювання):', color='#bdbdbd', fontsize=9.5)
    for j, (lab, v) in enumerate((('ax_mg', ax_mg), ('ay_mg', ay_mg), ('az_mg', az_mg))):
        y = 125 + j * 24
        ax.text(380, y, '%s %+5d мг' % (lab, v), color='#e8e8e8', fontsize=10, family='monospace', va='center')
        x0, w = 560, 360
        ax.add_patch(Rectangle((x0, y - 6), w, 12, fc='#2a2a2a', ec='none'))
        for th, col in ((300, '#777'), (-300, '#777')):
            ax.plot([x0 + w / 2 + th / 1100 * w] * 2, [y - 9, y + 9], color=col, lw=1)
        val = max(-1100, min(1100, v)) / 1100 * w / 2
        ax.add_patch(Rectangle((x0 + w / 2 + min(0, val), y - 5), abs(val), 10, fc='#5fa8d3', ec='none'))
    names = [n for b, n in ((1, 'вперед'), (2, 'назад'), (4, 'вліво'), (8, 'вправо')) if int(tilt) & b]
    ax.text(380, 205, 'нахил: %s' % (', '.join(names) if names else 'немає (|a| < 300 мг)'), color='#9fd39f', fontsize=10.5)
    # декодер SPI
    ax.add_patch(Rectangle((380, 240), 555, 255, fc='#000000', ec='#5a5a5a', lw=1.5))
    ax.add_patch(Rectangle((380, 220), 555, 20, fc='#d4d0c8', ec='#5a5a5a', lw=1.0))
    ax.text(388, 230, 'Декодер SPI1 (MOSI / MISO), останні кадри', color='#000', fontsize=8.5, va='center')
    j = bisect.bisect_right(FR_STOP, t)
    shown = FR[max(0, j - 9):j]
    for r, f in enumerate(shown):
        raw, txt = fr_text(f)
        col = '#f0d060' if r == len(shown) - 1 else '#c8c8c8'
        ax.text(390, 257 + r * 26, '%8.3f' % (f['start'] / 1e9), color='#777', fontsize=8.5, family='monospace', va='center')
        ax.text(460, 257 + r * 26, raw, color=col, fontsize=8.5, family='monospace', va='center')
        ax.text(770, 257 + r * 26, txt, color=col, fontsize=8.5, family='monospace', va='center')
    ax.text(24, 525, 'ІА-з41 Гарбєр М.О., варіант 4', color='#8a8a8a', fontsize=9)
    ax.text(936, 525, 'віртуальний час %.2f с' % (t / 1e9), color='#8a8a8a', fontsize=9, ha='right')
    fig.savefig(os.path.join(fdir, 'f%04d.png' % i), facecolor=BG)
    plt.close(fig)


if __name__ == '__main__':
    n = int(T_END // STEP) + 1
    start = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    stop = int(sys.argv[5]) if len(sys.argv) > 5 else n
    for i in range(start, min(stop, n)):
        frame(i)
    print('frames %d..%d of %d' % (start, min(stop, n) - 1, n))
