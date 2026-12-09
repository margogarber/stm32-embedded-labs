#!/usr/bin/env python3
"""Lab5: відео симуляції з трейсу traces/lab5_uart.vcd.
Кадр = 10 мс віртуального часу, 25 кадр/с, тобто 0,4x від реального темпу.
Ліворуч плата зі світлодіодами, праворуч вікно термінала (на стенді це PuTTY): що надіслала плата
до цього моменту, з темпом 19200 біт/с. Внизу останні натиснуті клавіші.
python3 renode/make_video.py traces/lab5_uart.vcd /tmp/frames [start stop]
ffmpeg -framerate 25 -i /tmp/frames/f%04d.png -c:v libx264 -pix_fmt yuv420p lab5.mp4
"""
import os, sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle
sys.path.insert(0, os.path.dirname(__file__))
from uart_check import load_vcd, decode, level_at  # noqa: E402

BIT = 1e9 / 19204.4
STEP = 10e6                      # 10 мс на кадр
ch, t_end = load_vcd(sys.argv[1])
fdir = sys.argv[2]
os.makedirs(fdir, exist_ok=True)
rx = decode(ch['USART3_RX_PD9'], BIT)
tx = decode(ch['USART3_TX_PD8'], BIT)
LEDS = ['LED_GREEN_PD12', 'LED_ORANGE_PD13', 'LED_RED_PD14', 'LED_BLUE_PD15']
RGB = [(0.18, 0.90, 0.30), (1.0, 0.55, 0.10), (0.95, 0.15, 0.15), (0.20, 0.45, 1.0)]
BG = '#1b1c20'


def mix(rgb, k):
    base = (0.22, 0.20, 0.18)
    return tuple(b + (c - b) * k for b, c in zip(base, rgb))


def term_lines(t):
    # байт з'являється в терміналі після свого стоп-біта
    s = bytes(b for tf, b, _ in tx if tf + 10 * BIT <= t).decode('ascii')
    lines = s.replace('\r', '').split('\n')
    return lines[-17:]


def keyname(b):
    return {13: 'Enter', 10: 'LF', 32: 'Space'}.get(b, chr(b))


def frame(i):
    t = i * STEP
    fig = plt.figure(figsize=(9.6, 6.0), dpi=100)
    fig.patch.set_facecolor(BG)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 960); ax.set_ylim(600, 0); ax.axis('off')
    ax.text(24, 30, 'Lab5 «Communication interfaces (USART)» — STM32F407VG', color='#e8e8e8', fontsize=15, va='center')
    ax.text(24, 56, 'Симуляція в Renode 1.16.1 (stm32f4_discovery), USART3 PD8/PD9, 19200 біт/с, 8N1, '
            'без керування потоком', color='#9a9a9a', fontsize=9, va='center')
    # плата
    ax.add_patch(FancyBboxPatch((40, 110), 300, 300, boxstyle='round,pad=0,rounding_size=14',
                                fc='#0f4a2c', ec='#3a8a52', lw=2))
    ax.add_patch(Rectangle((160, 230), 60, 60, fc='#222', ec='#333'))
    ax.text(190, 260, 'STM32\nF407', color='#888', fontsize=8, ha='center', va='center')
    pos = [(110, 260, 'LD4 PD12'), (190, 175, 'LD3 PD13'), (270, 260, 'LD5 PD14'), (190, 345, 'LD6 PD15')]
    for (x, y, lab), rgb, name in zip(pos, RGB, LEDS):
        on = level_at(ch[name], t)
        if on:
            ax.add_patch(Circle((x, y), 34, fc=rgb, alpha=0.2, ec='none'))
        ax.add_patch(Circle((x, y), 19, fc=mix(rgb, 1.0 if on else 0.0), ec='#444'))
        ax.text(x, y + 36, lab, color='#cfcfcf', fontsize=9, ha='center')
    # лінії RX/TX: горять, поки йде кадр
    rx_busy = any(tf <= t < tf + 10 * BIT + 3e6 for tf, _, _ in rx)
    tx_busy = any(tf <= t < tf + 10 * BIT for tf, _, _ in tx)
    ax.text(60, 440, 'PD9 RX', color='#f0d060' if rx_busy else '#666', fontsize=10, family='monospace')
    ax.text(190, 440, 'PD8 TX', color='#f0d060' if tx_busy else '#666', fontsize=10, family='monospace')
    # натиснуті клавіші
    pressed = [keyname(b) for tf, b, _ in rx if tf + 10 * BIT <= t]
    ax.text(40, 485, 'Натиснуті клавіші:', color='#bdbdbd', fontsize=10)
    ax.text(40, 512, '  '.join(pressed[-9:]), color='#f0d060', fontsize=13, family='monospace')
    ax.text(40, 548, '1/q 2/w 3/e 4/r — LED увімк./вимк.,  a — усі,  z — жоден,  h — підказка',
            color='#8a8a8a', fontsize=8.5)
    # термінал
    ax.add_patch(Rectangle((370, 90), 570, 470, fc='#000000', ec='#5a5a5a', lw=1.5))
    ax.add_patch(Rectangle((370, 70), 570, 20, fc='#d4d0c8', ec='#5a5a5a', lw=1.0))
    ax.text(378, 80, 'Термінал USART3 (в Renode замість PuTTY): 19200, 8 data, no parity, 1 stop, flow none', color='#000',
            fontsize=8.5, va='center')
    for k, line in enumerate(term_lines(t)):
        ax.text(380, 106 + k * 26.5, line, color='#c8c8c8', fontsize=10.5, family='monospace', va='center')
    ax.text(24, 585, 'ІА-з41 Гарбєр М.О., варіант 4', color='#8a8a8a', fontsize=9)
    ax.text(940, 585, 'віртуальний час %.2f с' % (t / 1e9), color='#8a8a8a', fontsize=9, ha='right')
    fig.savefig(os.path.join(fdir, 'f%04d.png' % i), facecolor=BG)
    plt.close(fig)


n = int(t_end // STEP) + 1
start = int(sys.argv[3]) if len(sys.argv) > 3 else 0
stop = int(sys.argv[4]) if len(sys.argv) > 4 else n
for i in range(start, min(stop, n)):
    frame(i)
print('frames %d..%d of %d' % (start, min(stop, n) - 1, n))
