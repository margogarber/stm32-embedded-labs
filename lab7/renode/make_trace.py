#!/usr/bin/env python3
"""Lab7: VCD для PulseView з журналу моделі LIS302DL.

Модель SPI1 у Renode не змінює рівні на PA5/PA6/PA7: байт іде до датчика цілим
і відповідь повертається одразу. Тому SCK, MOSI і MISO тут будуються з журналу
байтів за правилами SPI режиму 3 (CPOL = 1, CPHA = 1) на 5,25 МГц
(APB2 84 МГц / 16): у спокої SCK = 1, на спаді SCK обидві сторони виставляють
наступний біт, на підйомі читають. Старший біт першим.
Кадр починається в момент спаду CS з журналу. Від спаду CS до першого спаду
SCK і від останнього підйому SCK до підйому CS взято по 1 мкс, байти йдуть
впритул: такі паузи дає блокуючий HAL_SPI_TransmitReceive на 168 МГц, але
точних значень Renode не дає. Під час байта команди MISO у третьому стані,
у трейсі він стоїть в одиниці.
python3 renode/make_trace.py traces/lab7_spi_events.csv traces/lab7_leds.csv traces/lab7_spi.vcd
"""
import json
import sys

HALF = 1e9 / 5.25e6 / 2          # 95,24 нс: половина періоду SCK
T_CS = 1000.0                     # нс від CS до першого фронту і від останнього до CS
T_GAP = 2000.0                    # мінімальна пауза між кадрами


def load_events(path):
    ev = []
    for line in open(path).read().splitlines()[1:]:
        t, k, d = line.split(',', 2)
        ev.append((float(t) * 1e6, k, d))
    return ev


def frames(ev):
    """[(t_ns, [(mosi, miso)])]. Перша пара cs 0/1 на 0 мс - це PE3 до MX_GPIO_Init
    (після reset вивід у нулі), байтів у ній немає, її пропускаємо."""
    out, cur = [], None
    for t, k, d in ev:
        if k == 'cs' and d == '0':
            cur = (t, [])
        elif k == 'x' and cur is not None:
            a, b = d.split()
            cur[1].append((int(a, 16), 0xFF if b == '--' else int(b, 16)))
        elif k == 'cs' and d == '1' and cur is not None:
            if cur[1]:
                out.append(cur)
            cur = None
    return out


class Lines:
    def __init__(self):
        self.ch = {'cs': [], 'sck': [], 'mosi': [], 'miso': []}
        self.last = {'cs': 1, 'sck': 1, 'mosi': 1, 'miso': 1}

    def set(self, name, t, v):
        if v != self.last[name]:
            self.ch[name].append((int(round(t)), v))
            self.last[name] = v

    def frame(self, t, data):
        self.set('cs', t, 0)
        c = t + T_CS
        for mosi, miso in data:
            for i in range(7, -1, -1):
                self.set('sck', c, 0)
                self.set('mosi', c + 5, (mosi >> i) & 1)
                self.set('miso', c + 15, (miso >> i) & 1)
                self.set('sck', c + HALF, 1)
                c += 2 * HALF
        self.set('mosi', c + 5, 1)
        self.set('miso', c + 15, 1)
        end = c + T_CS
        self.set('cs', end, 1)
        return end


def main():
    ev = load_events(sys.argv[1])
    leds = [l.split(',') for l in open(sys.argv[2]).read().splitlines()[1:]]
    out = sys.argv[3]
    lines = Lines()
    placed, end = [], -1e18
    for t, data in frames(ev):
        t0 = max(t, end + T_GAP)
        end = lines.frame(t0, data)
        placed.append({'t_log': t, 'start': t0, 'stop': end,
                       'mosi': [a for a, _ in data], 'miso': [b for _, b in data]})

    sig = [('!', 'LED_GREEN_PD12'), ('"', 'LED_ORANGE_PD13'), ('#', 'LED_RED_PD14'),
           ('$', 'LED_BLUE_PD15'), ('%', 'SPI1_SCK_PA5'), ('&', 'SPI1_MOSI_PA7'),
           ("'", 'SPI1_MISO_PA6'), ('(', 'MEMS_CS_PE3')]
    key = {'sck': '%', 'mosi': '&', 'miso': "'", 'cs': '('}
    ch = [(int(float(t) * 1e6), sig[int(i)][0], int(s)) for t, i, s in leds]
    for n, k in key.items():
        ch += [(t, k, v) for t, v in lines.ch[n]]
    ch.sort(key=lambda c: c[0])
    t_end = max(int(ev[-1][0]), ch[-1][0]) + 500_000_000

    with open(out, 'w') as f:
        f.write('$date Lab7 Renode trace $end\n')
        f.write('$version Renode stm32f4_discovery, SPI1 mode 3 5.25 MHz, LIS302DL CS PE3 $end\n')
        f.write('$timescale 1ns $end\n$scope module stm32f407 $end\n')
        for i, n in sig:
            f.write('$var wire 1 %s %s $end\n' % (i, n))
        f.write('$upscope $end\n$enddefinitions $end\n#0\n$dumpvars\n')
        for i, n in sig:
            f.write('%d%s\n' % (0 if n.startswith('LED') else 1, i))
        f.write('$end\n')
        last = None
        for t, i, v in ch:
            if t != last:
                f.write('#%d\n' % t)
                last = t
            f.write('%d%s\n' % (v, i))
        f.write('#%d\n' % t_end)
    json.dump({'frames': placed, 't_end': t_end}, open(out.replace('.vcd', '_bus.json'), 'w'))
    shift = max(p['start'] - p['t_log'] for p in placed)
    print('%d frames, %d bytes, SCK %d edges, max shift from log %.1f us, end %.3f s -> %s'
          % (len(placed), sum(len(p['mosi']) for p in placed), len(lines.ch['sck']),
             shift / 1e3, t_end / 1e9, out))


if __name__ == '__main__':
    main()
