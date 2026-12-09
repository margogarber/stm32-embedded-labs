#!/usr/bin/env python3
"""Lab5: VCD для PulseView з журналу Renode.

Renode передає байти USART миттєво і не моделює рівні на PD8/PD9, тому лінії
TX і RX тут будуються зі списку байтів: кадр 8N1, біт = 16 * BRR / PCLK1.
  RX (PD9): стоп-біт кадру закінчується в момент, коли байт потрапив у USART3_DR.
  TX (PD8): кадр починається, коли прошивка записала байт у DR, але не раніше,
            ніж закінчився попередній кадр (так працює зсувний регістр).
python3 renode/make_trace.py traces/lab5_uart_events.csv traces/lab5_regs.txt traces/lab5_uart.vcd
"""
import sys

PCLK1 = 42_000_000


def load_events(path):
    ev = []
    for line in open(path).read().splitlines()[1:]:
        t, k, v = line.split(',')
        ev.append((int(t), k, int(v)))
    return ev


def read_brr(path):
    for line in open(path):
        if line.startswith('USART3_BRR'):
            return int(line.split()[2], 16)
    raise SystemExit('BRR не знайдено')


def frames(ev, kind, bit_ns):
    """[(start_ns, byte)] без накладання кадрів"""
    out, prev_end = [], -1
    for t, k, v in ev:
        if k != kind:
            continue
        start = t - 10 * bit_ns if kind == 'rx' else t
        start = max(start, prev_end)
        out.append((start, v))
        prev_end = start + 10 * bit_ns
    return out


def frame_edges(fr, bit_ns):
    """перепади лінії: idle = 1, start = 0, D0..D7 молодшим бітом вперед, stop = 1"""
    edges, level = [], 1
    for start, b in fr:
        bits = [0] + [(b >> i) & 1 for i in range(8)] + [1]
        for i, v in enumerate(bits):
            if v != level:
                edges.append((int(round(start + i * bit_ns)), v))
                level = v
    return edges


def main():
    ev = load_events(sys.argv[1])
    brr = read_brr(sys.argv[2])
    out = sys.argv[3]
    usartdiv = brr / 16.0
    baud = PCLK1 / (16 * usartdiv)
    bit_ns = 1e9 / baud
    t_end = ev[-1][0]
    rx = frames(ev, 'rx', bit_ns)
    tx = frames(ev, 'tx', bit_ns)
    t_end = max(t_end, int(tx[-1][0] + 10 * bit_ns) + 1000)

    sig = [('!', 'LED_GREEN_PD12'), ('"', 'LED_ORANGE_PD13'), ('#', 'LED_RED_PD14'),
           ('$', 'LED_BLUE_PD15'), ('%', 'USART3_RX_PD9'), ('&', 'USART3_TX_PD8')]
    changes = []
    for t, k, v in ev:
        if k.startswith('led'):
            changes.append((t, sig[int(k[3])][0], v))
    changes += [(t, '%', v) for t, v in frame_edges(rx, bit_ns)]
    changes += [(t, '&', v) for t, v in frame_edges(tx, bit_ns)]
    changes.sort(key=lambda c: c[0])

    with open(out, 'w') as f:
        f.write('$date Lab5 Renode trace $end\n')
        f.write('$version Renode stm32f4_discovery, USART3 BRR=0x%03X, %.1f baud $end\n' % (brr, baud))
        f.write('$timescale 1ns $end\n$scope module stm32f407 $end\n')
        for i, n in sig:
            f.write('$var wire 1 %s %s $end\n' % (i, n))
        f.write('$upscope $end\n$enddefinitions $end\n#0\n$dumpvars\n')
        for i, n in sig:
            f.write('%d%s\n' % (1 if n.startswith('USART') else 0, i))
        f.write('$end\n')
        last = None
        for t, i, v in changes:
            if t != last:
                f.write('#%d\n' % t)
                last = t
            f.write('%d%s\n' % (v, i))
        f.write('#%d\n' % t_end)
    print('BRR 0x%03X -> USARTDIV %.4f -> %.1f baud (%.3f %%), bit %.2f us'
          % (brr, usartdiv, baud, (baud / 19200 - 1) * 100, bit_ns / 1000))
    print('RX %d bytes, TX %d bytes, %d edges, end %.3f s -> %s'
          % (len(rx), len(tx), len(changes), t_end / 1e9, out))


if __name__ == '__main__':
    main()
