#!/usr/bin/env python3
"""Lab5: картинки трейсу у вигляді логічного аналізатора (як PulseView з декодером UART).
python3 renode/plot_uart.py traces/lab5_uart.vcd traces/
"""
import os, sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(__file__))
from uart_check import load_vcd, decode  # noqa: E402

BAUD = 19204.4
BIT = 1e9 / BAUD
ch, t_end = load_vcd(sys.argv[1])
out = sys.argv[2]
LANES = [('LED_GREEN_PD12', 'PD12 LED зел.', '#2e9e44'), ('LED_ORANGE_PD13', 'PD13 LED оранж.', '#e07b00'),
         ('LED_RED_PD14', 'PD14 LED черв.', '#d02020'), ('LED_BLUE_PD15', 'PD15 LED син.', '#2a5bd7'),
         ('USART3_RX_PD9', 'PD9 USART3 RX', '#555555'), ('USART3_TX_PD8', 'PD8 USART3 TX', '#555555')]
DEC = {n: decode(ch[n], BIT) for n in ('USART3_RX_PD9', 'USART3_TX_PD8')}


def label(b):
    return {13: '\\r', 10: '\\n', 32: '␣'}.get(b, chr(b))


def steps(edges, t0, t1):
    v0 = edges[0][1]
    for t, v in edges:
        if t <= t0:
            v0 = v
    xs, ys = [t0], [v0]
    for t, v in edges:
        if t0 < t < t1:
            xs += [t, t]; ys += [ys[-1], v]
    xs.append(t1); ys.append(ys[-1])
    return xs, ys


def plot(t0, t1, unit, fname, title, bits=None, dec=True, keys=False):
    k = {'s': 1e9, 'ms': 1e6, 'us': 1e3}[unit]
    fig, ax = plt.subplots(figsize=(13, 6.2), dpi=110)
    n = len(LANES)
    for i, (name, lab, col) in enumerate(LANES):
        y0 = (n - 1 - i) * 1.6
        xs, ys = steps(ch[name], t0, t1)
        ax.plot([x / k for x in xs], [y0 + 0.9 * y for y in ys], color=col, lw=1.3, drawstyle='default')
        ax.text(t0 / k - (t1 - t0) / k * 0.01, y0 + 0.45, lab, ha='right', va='center', fontsize=9)
        if name.startswith('USART') and (dec or keys):
            groups = []                       # близькі натискання підписуємо одним рядком
            for tf, b, _ in DEC[name]:
                if groups and tf - groups[-1][1] < 20e6:
                    groups[-1][2] += label(b); groups[-1][1] = tf
                else:
                    groups.append([tf, tf, label(b)])
            if keys and not dec and name == 'USART3_RX_PD9':
                for tf, _, txt in groups:
                    ax.text(tf / k, y0 + 1.05, txt, ha='center', va='bottom', fontsize=9,
                            family='monospace', color='#333')
            for tf, b, _ in DEC[name]:
                if tf < t0 or tf + 9 * BIT > t1:
                    continue
                if dec:
                    ax.add_patch(plt.Rectangle((tf / k, y0 - 0.55), 9 * BIT / k, 0.42,
                                               fc='#f3e7a5', ec='#b49b2a', lw=0.6))
                    ax.text((tf + 4.5 * BIT) / k, y0 - 0.34, label(b), ha='center', va='center',
                            fontsize=8 if (t1 - t0) < 30e6 else 6, family='monospace')
    if bits:
        tf, b = bits
        y0 = 1 * 1.6
        names = ['start'] + ['D%d=%d' % (i, (b >> i) & 1) for i in range(8)] + ['stop']
        for i, nm in enumerate(names):
            ax.axvline((tf + i * BIT) / k, color='#bbbbbb', lw=0.6, ls=':')
            ax.text((tf + (i + 0.5) * BIT) / k, y0 + 1.15, nm, ha='center', fontsize=8.5)
            ax.plot([(tf + (i + 0.5) * BIT) / k], [y0 + 0.9 * (0 if i == 0 else 1 if i == 9 else (b >> (i - 1)) & 1)],
                    'o', ms=3, color='#c03030')
        ax.axvline((tf + 10 * BIT) / k, color='#bbbbbb', lw=0.6, ls=':')
    ax.set_xlim(t0 / k - (t1 - t0) / k * 0.13, t1 / k)
    ax.set_ylim(-0.8, n * 1.6 + 0.2)
    ax.set_yticks([])
    for s in ('left', 'right', 'top'):
        ax.spines[s].set_visible(False)
    ax.set_xlabel('час, %s' % {'s': 'с', 'ms': 'мс', 'us': 'мкс'}[unit])
    ax.set_title(title, fontsize=11, loc='left')
    ax.grid(axis='x', color='#eeeeee')
    fig.text(0.99, 0.01, 'Renode 1.16.1, stm32f4_discovery, USART3 19200 8N1 | ІА-з41 Гарбєр М.О., варіант 4',
             ha='right', fontsize=7.5, color='#777')
    fig.tight_layout()
    fig.savefig(os.path.join(out, fname))
    plt.close(fig)
    print(fname)


rx = DEC['USART3_RX_PD9']
plot(0, t_end, 's', 'lab5_overview.png',
     'Lab5: увесь прогін, 19 натискань клавіш і відповіді плати', dec=False, keys=True)
t1 = rx[0][0]                        # клавіша '1'
plot(t1 - 1.5e6, t1 + 19e6, 'ms', 'lab5_cmd_zoom.png',
     "Клавіша '1': кадр на RX, зелений LED вмикається, плата відповідає рядком стану на TX")
plot(t1 - 60e3, t1 + 11 * BIT, 'us', 'lab5_frame_zoom.png',
     "Один кадр 8N1: символ '1' = 0x31, молодший біт іде першим, біт = 52,07 мкс", bits=(t1, rx[0][1]))
tp = [tf for tf, b, _ in rx if b == ord('1')][1]   # вставка "13e"
plot(tp - 0.5e6, tp + 52e6, 'ms', 'lab5_paste_zoom.png',
     "Три символи підряд '13e': байти лягають у кільцевий буфер, відповіді йдуть одна за одною")
