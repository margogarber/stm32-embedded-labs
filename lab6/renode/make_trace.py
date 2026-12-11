#!/usr/bin/env python3
"""Lab6: VCD для PulseView з журналу моделі CS43L22.

Renode не моделює рівні на PB6/PB9: модель I2C1 передає байти слейву цілими
транзакціями. Тому SCL і SDA тут будуються зі списку транзакцій за правилами
шини I2C у стандартному режимі: 100 кГц (CCR = 210 при PCLK1 = 42 МГц,
SCL 5 мкс у нулі і 5 мкс в одиниці), START, 8 біт старшим уперед, ACK/NACK,
повторний START, STOP.
Транзакція починається в момент з журналу, але не раніше, ніж закінчилась
попередня плюс 20 мкс вільної шини. Регістр CS43L22 змінюється на STOP.
python3 renode/make_trace.py traces/lab6_i2c_events.csv traces/lab6_leds.csv traces/lab6_i2c.vcd
"""
import json
import sys

ADDR_W, ADDR_R = 0x94, 0x95
US = 1000                       # нс
T_LOW = T_HIGH = 5 * US         # 100 кГц
T_HD_STA = 4 * US
T_SU_STA = 5 * US
T_SU_STO = 4 * US
T_SETUP = 1250                  # SDA міняється через 1,25 мкс після спаду SCL
T_BUF = 20 * US


def load_events(path):
    ev = []
    for line in open(path).read().splitlines()[1:]:
        t, k, d = line.split(',', 2)
        ev.append((float(t) * 1e6, k, [int(x, 16) for x in d.split()] if k in ('w', 'r') else d))
    return ev


def transactions(ev):
    """[(t_ns, 'write'|'read', [байти після адреси], [прочитані байти])], плюс зміни RESET"""
    out, rst = [], []
    i = 0
    while i < len(ev):
        t, k, d = ev[i]
        if k == 'rst':
            rst.append((t, int(d)))
        elif k == 'w':
            # w(1 байт) p r(...) p: Mem_Read з повторним START
            if len(d) == 1 and i + 2 < len(ev) and ev[i + 2][1] == 'r':
                out.append((t, 'read', d, ev[i + 2][2]))
                i += 3
                continue
            out.append((t, 'write', d, []))
        i += 1
    return out, rst


class Bus:
    def __init__(self):
        self.scl, self.sda = [], []     # (t_ns, рівень)
        self.l_scl = self.l_sda = 1

    def set(self, line, t, v):
        if line == 'scl' and v != self.l_scl:
            self.scl.append((int(t), v)); self.l_scl = v
        if line == 'sda' and v != self.l_sda:
            self.sda.append((int(t), v)); self.l_sda = v

    def start(self, t):
        self.set('sda', t, 0)
        self.set('scl', t + T_HD_STA, 0)
        return t + T_HD_STA

    def restart(self, t):
        self.set('sda', t + T_SETUP, 1)
        self.set('scl', t + T_LOW, 1)
        self.set('sda', t + T_LOW + T_SU_STA, 0)
        self.set('scl', t + T_LOW + T_SU_STA + T_HD_STA, 0)
        return t + T_LOW + T_SU_STA + T_HD_STA

    def bit(self, t, v):
        self.set('sda', t + T_SETUP, v)
        self.set('scl', t + T_LOW, 1)
        self.set('scl', t + T_LOW + T_HIGH, 0)
        return t + T_LOW + T_HIGH

    def byte(self, t, b, ack=True):
        for i in range(7, -1, -1):
            t = self.bit(t, (b >> i) & 1)
        return self.bit(t, 0 if ack else 1)

    def stop(self, t):
        self.set('sda', t + T_SETUP, 0)
        self.set('scl', t + T_LOW, 1)
        self.set('sda', t + T_LOW + T_SU_STO, 1)
        return t + T_LOW + T_SU_STO


def build(ev):
    trs, rst = transactions(ev)
    bus = Bus()
    placed = []          # для make_audio.py, plot і перевірки
    end = 0
    for t, kind, wr, rd in trs:
        t0 = max(t, end + T_BUF)
        c = bus.start(t0)
        c = bus.byte(c, ADDR_W)
        for b in wr:
            c = bus.byte(c, b)
        if kind == 'read':
            c = bus.restart(c)
            c = bus.byte(c, ADDR_R)
            for j, b in enumerate(rd):
                c = bus.byte(c, b, ack=(j < len(rd) - 1))   # останній байт master не підтверджує
        end = bus.stop(c)
        placed.append({'t_log': t, 'start': t0, 'stop': end, 'kind': kind, 'wr': wr, 'rd': rd})
    return bus, placed, rst


def beep_edges(placed):
    """BEEP на виході генератора: 1, коли BEEP[7:6] = 11 і кодек увімкнений (0x02 = 0x9E)"""
    regs = {0x02: 0x01, 0x1C: 0x00, 0x1E: 0x00}
    out, level = [], 0
    for p in placed:
        if p['kind'] != 'write' or len(p['wr']) < 2:
            continue
        regs[p['wr'][0] & 0x7F] = p['wr'][1]
        v = 1 if (regs[0x1E] >> 6) == 3 and regs[0x02] == 0x9E else 0
        if v != level:
            out.append((p['stop'], v, regs[0x1C] >> 4)); level = v
    return out


def main():
    ev = load_events(sys.argv[1])
    leds = [l.split(',') for l in open(sys.argv[2]).read().splitlines()[1:]]
    out = sys.argv[3]
    bus, placed, rst = build(ev)
    beep = beep_edges(placed)

    sig = [('!', 'LED_GREEN_PD12'), ('"', 'LED_ORANGE_PD13'), ('#', 'LED_RED_PD14'),
           ('$', 'LED_BLUE_PD15'), ('%', 'AUDIO_RST_PD4'), ('&', 'I2C1_SCL_PB6'),
           ("'", 'I2C1_SDA_PB9'), ('(', 'CS43L22_BEEP_model')]
    ch = []
    ch += [(int(float(t) * 1e6), sig[int(i)][0], int(s)) for t, i, s in leds]
    ch += [(int(t), '%', v) for t, v in rst]
    ch += [(t, '&', v) for t, v in bus.scl]
    ch += [(t, "'", v) for t, v in bus.sda]
    ch += [(t, '(', v) for t, v, _ in beep]
    ch.sort(key=lambda c: c[0])
    t_end = max(int(ev[-1][0]), ch[-1][0]) + 2_000_000_000

    with open(out, 'w') as f:
        f.write('$date Lab6 Renode trace $end\n')
        f.write('$version Renode stm32f4_discovery, I2C1 100 kHz, CS43L22 @0x94 $end\n')
        f.write('$timescale 1ns $end\n$scope module stm32f407 $end\n')
        for i, n in sig:
            f.write('$var wire 1 %s %s $end\n' % (i, n))
        f.write('$upscope $end\n$enddefinitions $end\n#0\n$dumpvars\n')
        for i, n in sig:
            f.write('%d%s\n' % (1 if n.startswith('I2C') else 0, i))
        f.write('$end\n')
        last = None
        for t, i, v in ch:
            if t != last:
                f.write('#%d\n' % t)
                last = t
            f.write('%d%s\n' % (v, i))
        f.write('#%d\n' % t_end)
    json.dump({'transactions': placed, 'beep': beep, 't_end': t_end},
              open(out.replace('.vcd', '_bus.json'), 'w'))
    shift = max(p['start'] - p['t_log'] for p in placed)
    print('%d transactions (%d write, %d read), SCL %d edges, SDA %d edges, beep on %d times'
          % (len(placed), sum(p['kind'] == 'write' for p in placed), sum(p['kind'] == 'read' for p in placed),
             len(bus.scl), len(bus.sda), sum(v for _, v, _ in beep)))
    print('max shift from log time %.1f us, end %.3f s -> %s' % (shift / 1e3, t_end / 1e9, out))


if __name__ == '__main__':
    main()
