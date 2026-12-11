#!/usr/bin/env python3
"""Lab6: кадри відео симуляції з traces/lab6_i2c.vcd і traces/lab6_i2c_bus.json.
25 кадр/с у реальному темпі, щоб збігалося зі звуком з make_audio.py.
Ліворуч плата: світлодіоди, CS43L22, роз'єм навушників. Праворуч декодер I2C1
(останні транзакції), поточна нота і хід мелодії.
python3 renode/make_video.py traces/lab6_i2c.vcd /tmp/frames [start stop]
ffmpeg -framerate 25 -i /tmp/frames/f%04d.png -i lab6_beep.wav -c:v libx264 -pix_fmt yuv420p -c:a aac -shortest lab6.mp4
"""
import bisect
import json
import os
import sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle
sys.path.insert(0, os.path.dirname(__file__))
from i2c_check import load_vcd  # noqa: E402

NOTES = ['C4', 'C5', 'D5', 'E5', 'F5', 'G5', 'A5', 'B5', 'C6', 'D6', 'E6', 'F6', 'G6', 'A6', 'B6', 'C7']
HZ = ['260,87', '521,74', '585,37', '666,67', '705,88', '774,19', '888,89', '1000,00',
      '1043,48', '1200,00', '1333,33', '1411,76', '1600,00', '1714,29', '2000,00', '2181,82']
STEP = 40e6                      # 40 мс на кадр, 25 кадр/с
ch, _ = load_vcd(sys.argv[1])
bus = json.load(open(sys.argv[1].replace('.vcd', '_bus.json')))
fdir = sys.argv[2]
os.makedirs(fdir, exist_ok=True)
TR = bus['transactions']
TR_STOP = [p['stop'] for p in TR]
t_end = bus['t_end']
BEEPS = [(a[0], b[0], a[2]) for a, b in zip(bus['beep'][0::2], bus['beep'][1::2])]
BEEP_ON = [b[0] for b in BEEPS]
LEDS = ['LED_GREEN_PD12', 'LED_ORANGE_PD13', 'LED_RED_PD14', 'LED_BLUE_PD15']
RGB = [(0.18, 0.90, 0.30), (1.0, 0.55, 0.10), (0.95, 0.15, 0.15), (0.20, 0.45, 1.0)]
BG = '#1b1c20'
LED_T = {n: [t for t, _ in ch[n]] for n in LEDS}
SCALE_END = BEEPS[15][1]
MEL = 42


def level(name, t):
    i = bisect.bisect_right(LED_T[name], t)
    return ch[name][i - 1][1] if i else 0


def mix(rgb, k):
    base = (0.22, 0.20, 0.18)
    return tuple(b + (c - b) * k for b, c in zip(base, rgb))


def tr_text(p):
    if p['kind'] == 'read':
        return 'S 94 %02X Sr 95 %02X N P' % (p['wr'][0], p['rd'][0]), 'read  0x%02X -> 0x%02X' % (p['wr'][0], p['rd'][0])
    r, v = p['wr'][0], p['wr'][1]
    note = ''
    if r == 0x1C:
        note = '  нота %s' % NOTES[v >> 4]
    elif r == 0x1E:
        note = '  beep %s' % ('ON' if v >> 6 == 3 else 'OFF')
    elif r == 0x02:
        note = '  power %s' % ('up' if v == 0x9E else 'down')
    return 'S 94 %02X %02X P' % (r, v), 'reg 0x%02X = 0x%02X%s' % (r, v, note)


def frame(i):
    t = i * STEP
    fig = plt.figure(figsize=(9.6, 5.4), dpi=100)
    fig.patch.set_facecolor(BG)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 960); ax.set_ylim(540, 0); ax.axis('off')
    ax.text(24, 28, 'Lab6 «Communication interfaces (I2C)» — STM32F407VG + CS43L22', color='#e8e8e8', fontsize=14, va='center')
    ax.text(24, 52, 'Renode 1.16.1 (stm32f4_discovery), I2C1 PB6/PB9 100 кГц, адреса 0x94, Beep Generator',
            color='#9a9a9a', fontsize=9, va='center')
    # плата
    ax.add_patch(FancyBboxPatch((30, 85), 320, 330, boxstyle='round,pad=0,rounding_size=14', fc='#0f4a2c', ec='#3a8a52', lw=2))
    ax.add_patch(Rectangle((150, 200), 60, 60, fc='#222', ec='#333'))
    ax.text(180, 230, 'STM32\nF407', color='#888', fontsize=8, ha='center', va='center')
    pos = [(100, 230, 'LD4'), (180, 145, 'LD3'), (260, 230, 'LD5'), (180, 315, 'LD6')]
    for (x, y, lab), rgb, name in zip(pos, RGB, LEDS):
        on = level(name, t)
        if on:
            ax.add_patch(Circle((x, y), 30, fc=rgb, alpha=0.2, ec='none'))
        ax.add_patch(Circle((x, y), 16, fc=mix(rgb, 1.0 if on else 0.0), ec='#444'))
        ax.text(x, y + 30, lab, color='#cfcfcf', fontsize=8, ha='center')
    # CS43L22 і навушники
    k = bisect.bisect_right(BEEP_ON, t) - 1
    playing = k >= 0 and BEEPS[k][0] <= t < BEEPS[k][1]
    ax.add_patch(Rectangle((60, 355), 80, 40, fc='#222', ec='#c9a227' if playing else '#333', lw=2 if playing else 1))
    ax.text(100, 375, 'CS43L22', color='#bbb', fontsize=8, ha='center', va='center')
    ax.add_patch(Circle((300, 375), 15, fc='#111', ec='#777', lw=2))
    ax.text(300, 403, '3,5 мм', color='#aaa', fontsize=7.5, ha='center')
    ax.plot([140, 285], [375, 375], color='#c9a227' if playing else '#444', lw=2)
    # нота
    ax.text(30, 450, 'Нота:', color='#bdbdbd', fontsize=11)
    if playing:
        n = BEEPS[k][2]
        ax.text(95, 450, '%s  %s Гц' % (NOTES[n], HZ[n]), color='#f0d060', fontsize=15, family='monospace')
    else:
        ax.text(95, 450, '—', color='#666', fontsize=15)
    done = bisect.bisect_right(BEEP_ON, t)
    if t < SCALE_END:
        stage = 'гама, усі 16 нот генератора: %d з 16' % min(done, 16)
    elif done < 16 + 3 * MEL or playing:
        rep = min((done - 17) // MEL + 1, 3) if done > 16 else 1
        stage = 'мелодія, прохід %d з 3, нота %d з %d' % (rep, (done - 17) % MEL + 1 if done > 16 else 0, MEL)
    else:
        stage = 'мелодія зіграна 3 рази, кодек вимкнено (0x02 = 0x9F)'
    ax.text(30, 482, stage, color='#9fd39f', fontsize=10)
    # декодер I2C
    ax.add_patch(Rectangle((380, 85), 555, 395, fc='#000000', ec='#5a5a5a', lw=1.5))
    ax.add_patch(Rectangle((380, 65), 555, 20, fc='#d4d0c8', ec='#5a5a5a', lw=1.0))
    ax.text(388, 75, 'Декодер I2C1 (SCL PB6, SDA PB9): останні транзакції', color='#000', fontsize=8.5, va='center')
    j = bisect.bisect_right(TR_STOP, t)
    shown = TR[max(0, j - 14):j]
    for r, p in enumerate(shown):
        raw, txt = tr_text(p)
        age = (t - p['stop']) / 1e6
        col = '#f0d060' if age < 120 else '#c8c8c8'
        ax.text(390, 103 + r * 26.5, '%9.3f' % (p['start'] / 1e9), color='#777', fontsize=9, family='monospace', va='center')
        ax.text(470, 103 + r * 26.5, raw, color=col, fontsize=9.5, family='monospace', va='center')
        ax.text(690, 103 + r * 26.5, txt, color=col, fontsize=9.5, family='monospace', va='center')
    ax.text(388, 498, 'Звук синтезовано з записів у регістри 0x1C і 0x1E: Renode не має аудіовиходу',
            color='#8a8a8a', fontsize=8)
    ax.text(24, 525, 'ІА-з41 Гарбєр М.О., варіант 4', color='#8a8a8a', fontsize=9)
    ax.text(936, 525, 'віртуальний час %.2f с' % (t / 1e9), color='#8a8a8a', fontsize=9, ha='right')
    fig.savefig(os.path.join(fdir, 'f%04d.png' % i), facecolor=BG)
    plt.close(fig)


n = int(t_end // STEP) + 1
start = int(sys.argv[3]) if len(sys.argv) > 3 else 0
stop = int(sys.argv[4]) if len(sys.argv) > 4 else n
for i in range(start, min(stop, n)):
    frame(i)
print('frames %d..%d of %d' % (start, min(stop, n) - 1, n))
