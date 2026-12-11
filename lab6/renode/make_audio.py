#!/usr/bin/env python3
"""Lab6: звукова доріжка з записів у регістри CS43L22.
У Renode немає аудіовиходу, тому звук тут синтезовано: синус з частотою ноти
(таблиця Beep Generator з даташита CS43L22) звучить між записами 0x1E = 0xC0
і 0x1E = 0x00, з наростанням і спадом по 5 мс, щоб не клацало.
python3 renode/make_audio.py traces/lab6_i2c_bus.json traces/lab6_beep.wav
"""
import json
import sys
import wave
import numpy as np

HZ = [260.87, 521.74, 585.37, 666.67, 705.88, 774.19, 888.89, 1000.00,
      1043.48, 1200.00, 1333.33, 1411.76, 1600.00, 1714.29, 2000.00, 2181.82]
FS = 48000
RAMP = int(0.005 * FS)
LEVEL = 0.35

bus = json.load(open(sys.argv[1]))
n = int(bus['t_end'] / 1e9 * FS)
out = np.zeros(n, dtype=np.float64)
edges = bus['beep']
count = 0
for (t_on, v_on, note), (t_off, v_off, _) in zip(edges[0::2], edges[1::2]):
    assert v_on == 1 and v_off == 0
    a, b = int(t_on / 1e9 * FS), int(t_off / 1e9 * FS)
    t = np.arange(b - a) / FS
    s = np.sin(2 * np.pi * HZ[note] * t)
    env = np.ones(b - a)
    env[:RAMP] = np.linspace(0, 1, RAMP)
    env[-RAMP:] = np.linspace(1, 0, RAMP)
    out[a:b] += LEVEL * s * env
    count += 1
pcm = (np.clip(out, -1, 1) * 32767).astype('<i2')
w = wave.open(sys.argv[2], 'wb')
w.setnchannels(1); w.setsampwidth(2); w.setframerate(FS)
w.writeframes(pcm.tobytes())
w.close()
print('%d notes, %.2f s, %d Hz -> %s' % (count, n / FS, FS, sys.argv[2]))
