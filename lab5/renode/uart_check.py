#!/usr/bin/env python3
"""Lab5: незалежна перевірка трейсу.
Декодує лінії USART3_RX_PD9 і USART3_TX_PD8 з VCD так, як це робить декодер UART
у PulseView (пошук спаду start-біта, вибірка в середині кожного біта, перевірка стоп-біта),
і звіряє байти з журналом Renode. Потім перевіряє, що кожна команда дала правильний
стан світлодіодів.
python3 renode/uart_check.py traces/lab5_uart.vcd traces/lab5_uart_events.csv [baud]
"""
import sys


def load_vcd(path):
    ids, ch, t = {}, {}, 0
    body = False
    for line in open(path):
        line = line.strip()
        if line.startswith('$var'):
            p = line.split()
            ids[p[3]] = p[4]
            ch[p[4]] = []
        elif line.startswith('$enddefinitions'):
            body = True
        elif body and line.startswith('#'):
            t = int(line[1:])
        elif body and line and line[0] in '01' and line[1:] in ids:
            ch[ids[line[1:]]].append((t, int(line[0])))
    return ch, t


def level_at(edges, t):
    v = edges[0][1] if edges else 1
    lo, hi = 0, len(edges)
    while lo < hi:                      # останній перепад не пізніше t
        mid = (lo + hi) // 2
        if edges[mid][0] <= t:
            lo = mid + 1
        else:
            hi = mid
    return edges[lo - 1][1] if lo else v


def decode(edges, bit_ns):
    out, i = [], 0
    falls = [t for t, v in edges if v == 0]
    t_free = -1
    for tf in falls:
        if tf < t_free:
            continue
        b = 0
        for k in range(8):
            b |= level_at(edges, tf + (1.5 + k) * bit_ns) << k
        stop = level_at(edges, tf + 9.5 * bit_ns)
        out.append((tf, b, stop))
        t_free = tf + 9.5 * bit_ns
    return out


def main():
    ch, t_end = load_vcd(sys.argv[1])
    baud = float(sys.argv[3]) if len(sys.argv) > 3 else 19204.4
    bit_ns = 1e9 / baud
    ev = [l.split(',') for l in open(sys.argv[2]).read().splitlines()[1:]]
    ok = True
    for name, kind in (('USART3_RX_PD9', 'rx'), ('USART3_TX_PD8', 'tx')):
        dec = decode(ch[name], bit_ns)
        ref = [int(v) for t, k, v in ev if k == kind]
        got = [b for _, b, _ in dec]
        bad_stop = sum(1 for _, _, s in dec if s != 1)
        same = got == ref
        ok &= same and bad_stop == 0
        print('%s: %d кадрів, збіг з журналом: %s, помилок стоп-біта: %d'
              % (name, len(dec), 'так' if same else 'НІ', bad_stop))
        if kind == 'rx':
            print('  прийнято:', ' '.join(repr(chr(b)) for b in got))
    text = bytes(b for _, b, _ in decode(ch['USART3_TX_PD8'], bit_ns)).decode('ascii')
    lines = [l for l in text.split('\r\n') if l]
    # кожен рядок стану "k: what  G:x O:x R:x B:x" має збігатися з рівнями LED у трейсі
    rx = decode(ch['USART3_RX_PD9'], bit_ns)
    leds = ['LED_GREEN_PD12', 'LED_ORANGE_PD13', 'LED_RED_PD14', 'LED_BLUE_PD15']
    status = [l for l in lines if ' G:' in l]
    k = 0
    for j, (tf, b, _) in enumerate(rx):
        if b in (13, 10, 32):
            continue
        k += 1
        line = status[k]       # status[0] - рядок "ready" після старту
        # стан LED дивимося через 1 мс після стоп-біта, а якщо наступний байт іде
        # впритул (вставка "13e"), то перед кінцем наступного кадру
        gap = rx[j + 1][0] - tf - 1000 if j + 1 < len(rx) else 1e6
        t_after = tf + 10 * bit_ns + min(1e6, gap)
        lv = [level_at(ch[n], t_after) for n in leds]
        want = [int(line.split(c + ':')[1][0]) for c in 'GORB']
        match = lv == want
        ok &= match
        print('  %-30s LED у трейсі %s %s' % (line, ''.join(map(str, lv)), 'OK' if match else 'НЕ ЗБІГАЄТЬСЯ'))
    print('Трейс %.3f с. Підсумок: %s' % (t_end / 1e9, 'усе збігається' if ok else 'є розбіжності'))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
