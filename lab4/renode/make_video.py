#!/usr/bin/env python3
"""Lab4: відео симуляції з журналу traces/lab4_adc_log.csv.
Кожен рядок журналу (20 мс віртуального часу) = один кадр, 25 кадр/с, тобто 0,5x.
python3 renode/make_video.py traces/lab4_adc_log.csv /tmp/frames out.mp4
"""
import sys, os, math, subprocess
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle, Wedge
sys.path.insert(0, os.path.dirname(__file__))
from adc_check import load_csv  # noqa: E402

rows = load_csv(sys.argv[1]); fdir = sys.argv[2]; out = sys.argv[3]
os.makedirs(fdir, exist_ok=True)
BG = '#1b1c20'
led_rgb = [(0.18, 0.90, 0.30), (1.0, 0.55, 0.10), (0.95, 0.15, 0.15), (0.20, 0.45, 1.0)]

def mix(rgb, k):
    base = (0.22, 0.20, 0.18)
    return tuple(b + (c - b) * k for b, c in zip(base, rgb))

def frame(i, r):
    fig = plt.figure(figsize=(9.6, 6.0), dpi=100)
    fig.patch.set_facecolor(BG)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 960); ax.set_ylim(600, 0); ax.axis('off')
    ax.text(24, 32, 'Lab4 «Analog to Digital Converter» — STM32F407VG', color='#e8e8e8', fontsize=15, va='center')
    ax.text(24, 60, 'Симуляція в Renode 1.16.1 (stm32f4_discovery), ADC1 IN1–IN3, TIM4 PWM 1 кГц, '
            '128 вимірювань на серію', color='#9a9a9a', fontsize=9, va='center')
    # плата
    ax.add_patch(FancyBboxPatch((120, 110), 330, 330, boxstyle='round,pad=0,rounding_size=14',
                                fc='#0f4a2c', ec='#3a8a52', lw=2))
    ax.add_patch(Rectangle((255, 245), 60, 60, fc='#222', ec='#333'))
    ax.text(285, 275, 'STM32\nF407', color='#888', fontsize=8, ha='center', va='center')
    pos = [(200, 275, 'LD4 PD12'), (285, 190, 'LD3 PD13'), (370, 275, 'LD5 PD14'), (285, 360, 'LD6 PD15')]
    k = [r['ccr1'] / 1000, r['ccr2'] / 1000, r['ccr3'] / 1000, 0.0]
    for (x, y, lab), rgb, kk in zip(pos, led_rgb, k):
        if kk > 0.02:
            ax.add_patch(Circle((x, y), 20 + 16 * kk, fc=rgb, alpha=0.18 * kk, ec='none'))
        ax.add_patch(Circle((x, y), 19, fc=mix(rgb, kk), ec='#444'))
        ax.text(x, y + 36, lab, color='#cfcfcf', fontsize=9, ha='center')
    # потенціометри
    for n in range(3):
        x, y = 170 + n * 115, 510
        u = r['u_set%d' % (n + 1)]
        ax.add_patch(Circle((x, y), 30, fc='#3b3b3f', ec='#777', lw=1.5))
        ax.add_patch(Wedge((x, y), 36, 225 - 270, 225, width=4, fc='#555', ec='none'))
        ax.add_patch(Wedge((x, y), 36, 225 - 270 * u / 3.0, 225, width=4, fc=led_rgb[n], ec='none'))
        a = math.radians(225 - 270 * u / 3.0)
        ax.plot([x, x + 24 * math.cos(a)], [y, y - 24 * math.sin(a)], color='#eee', lw=3)
        ax.text(x, y + 52, 'PA%d  %.3f В' % (n + 1, u), color='#cfcfcf', fontsize=9, ha='center')
    # таблиця значень
    x0 = 520
    ax.text(x0, 125, 'Віртуальний час: %.2f с    серія №%d' % (r['t_ms'] / 1000, r['cycles']),
            color='#bdbdbd', fontsize=12)
    ax.text(x0, 160, 'VREFINT код %d  →  VDDA = %d мВ' % (r['vref_raw'], r['vdda_mv']),
            color='#bdbdbd', fontsize=10, family='monospace')
    hdr = '%-4s %6s %11s %8s %7s' % ('', 'код', 'min..max', 'U, мВ', 'LED')
    ax.text(x0, 200, hdr, color='#8a8a8a', fontsize=10.5, family='monospace')
    for n in range(3):
        c = 'PA%d' % (n + 1)
        s = '%-4s %6d %5d..%-5d %7d %6.1f%%' % (c, r['raw_avg%d' % (n + 1)], r['raw_min%d' % (n + 1)],
                                                r['raw_max%d' % (n + 1)], r['mv%d' % (n + 1)],
                                                r['ccr%d' % (n + 1)] / 10)
        ax.text(x0, 232 + 30 * n, s, color=led_rgb[n], fontsize=10.5, family='monospace')
    ax.text(x0, 340, 'U = сума кодів · VDDA / (4095 · 128)', color='#8a8a8a', fontsize=10)
    ax.text(x0, 365, 'CCR = сума кодів · 1000 / (4095 · 128)', color='#8a8a8a', fontsize=10)
    t = r['t_ms']
    stage = ('стала напруга на PA1, як на віддаленому стенді' if t <= 1000 else
             'потенціометри в 13 положеннях по 0,4 с' if t <= 6200 else
             'плавний поворот PA1 від 0 до 3 В')
    ax.text(x0, 410, 'Етап: ' + stage, color='#d8d8d8', fontsize=10)
    ax.text(24, 580, 'ІА-з41 Гарбєр М.О., варіант 4', color='#8a8a8a', fontsize=9)
    fig.savefig(os.path.join(fdir, 'f%04d.png' % i), facecolor=BG)
    plt.close(fig)

start = int(sys.argv[4]) if len(sys.argv) > 4 else 0
stop = int(sys.argv[5]) if len(sys.argv) > 5 else len(rows)
for i in range(start, min(stop, len(rows))):
    frame(i, rows[i])
if stop >= len(rows):
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '25', '-i',
                           os.path.join(fdir, 'f%04d.png'), '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                           '-preset', 'veryfast', '-crf', '23', out])
    print('MP4', out)
