#!/usr/bin/env python3
"""Lab7: незалежний декодер SPI з VCD і звірка з журналом моделі LIS302DL.
Читає SCK, MOSI, MISO, CS, на кожному підйомі SCK при CS = 0 бере біт (режим 3),
складає байти й кадри і порівнює з тим, що бачив датчик.
python3 renode/spi_check.py traces/lab7_spi.vcd traces/lab7_spi_events.csv
"""
import bisect
import sys


def load_vcd(path):
    names, ch, t = {}, {}, 0
    body = False
    for line in open(path):
        line = line.strip()
        if line.startswith('$var'):
            p = line.split()
            names[p[3]] = p[4]
            ch[p[4]] = []
        elif line.startswith('$enddefinitions'):
            body = True
        elif body and line.startswith('#'):
            t = int(line[1:])
        elif body and line and line[0] in '01' and line[1:] in names:
            ch[names[line[1:]]].append((t, int(line[0])))
    return ch, t


def level(sig, t):
    ts = [x for x, _ in sig]
    i = bisect.bisect_right(ts, t)
    return sig[i - 1][1] if i else 1


def decode(ch):
    sck, cs = ch['SPI1_SCK_PA5'], ch['MEMS_CS_PE3']
    mosi_t = [t for t, _ in ch['SPI1_MOSI_PA7']]
    miso_t = [t for t, _ in ch['SPI1_MISO_PA6']]

    def lv(sig, ts, t):
        i = bisect.bisect_right(ts, t)
        return sig[i - 1][1] if i else 1

    frames, cur, bits = [], None, []
    events = [(t, 'cs', v) for t, v in cs] + [(t, 'sck', v) for t, v in sck]
    events.sort(key=lambda e: (e[0], e[1] != 'cs'))
    for t, k, v in events:
        if k == 'cs' and v == 0:
            cur, bits = [], []
        elif k == 'cs' and v == 1 and cur is not None:
            frames.append((t, cur, len(bits)))
            cur = None
        elif k == 'sck' and v == 1 and cur is not None:
            bits.append((lv(ch['SPI1_MOSI_PA7'], mosi_t, t), lv(ch['SPI1_MISO_PA6'], miso_t, t)))
            if len(bits) == 8:
                a = sum(b[0] << (7 - i) for i, b in enumerate(bits))
                b = sum(b[1] << (7 - i) for i, b in enumerate(bits))
                cur.append((a, b))
                bits = []
    return frames


def log_frames(path):
    out, cur = [], None
    for line in open(path).read().splitlines()[1:]:
        _, k, d = line.split(',', 2)
        if k == 'cs' and d == '0':
            cur = []
        elif k == 'x' and cur is not None:
            a, b = d.split()
            cur.append((int(a, 16), 0xFF if b == '--' else int(b, 16)))
        elif k == 'cs' and d == '1' and cur is not None:
            if cur:
                out.append(cur)
            cur = None
    return out


def main():
    ch, _ = load_vcd(sys.argv[1])
    dec = decode(ch)
    log = log_frames(sys.argv[2])
    bad = sum(1 for (_, d, _), l in zip(dec, log) if d != l)
    partial = sum(1 for _, _, rest in dec if rest)
    kinds = {}
    for _, d, _ in dec:
        cmd = d[0][0]
        k = ('read' if cmd & 0x80 else 'write') + (' 0x%02X' % (cmd & 0x3F)) + (' x%d' % (len(d) - 1))
        kinds[k] = kinds.get(k, 0) + 1
    sck = ch['SPI1_SCK_PA5']
    falls = [t for t, v in sck if v == 0]
    per = [b - a for a, b in zip(falls, falls[1:]) if b - a < 400]
    cs = ch['MEMS_CS_PE3']
    lows = [(a[0], b[0]) for a, b in zip(cs, cs[1:]) if a[1] == 0]
    starts = [a for a, _ in lows]
    gaps = [b - a for a, b in zip(starts, starts[1:])][10:]
    print('decoded %d frames, log %d frames, mismatches %d, frames with extra bits %d' % (len(dec), len(log), bad, partial))
    for k in sorted(kinds):
        print('  %-18s %d' % (k, kinds[k]))
    print('SCK period %.1f..%.1f ns -> %.2f MHz' % (min(per), max(per), 2e3 / (min(per) + max(per))))
    print('CS low: %.2f..%.2f us' % (min(b - a for a, b in lows) / 1e3, max(b - a for a, b in lows) / 1e3))
    print('poll period %.3f..%.3f ms' % (min(gaps) / 1e6, max(gaps) / 1e6))


if __name__ == '__main__':
    main()
