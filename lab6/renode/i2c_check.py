#!/usr/bin/env python3
"""Lab6: незалежний декодер I2C з VCD і звірка з журналом моделі CS43L22.
Декодер дивиться тільки на лінії SCL і SDA: START/STOP (SDA міняється при SCL = 1),
біти читаються на фронті SCL, кожен 9-й біт - ACK (0) або NACK (1).
python3 renode/i2c_check.py traces/lab6_i2c.vcd traces/lab6_i2c_events.csv
"""
import sys


def load_vcd(path):
    ids, ch, t, t_end = {}, {}, 0, 0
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
            t = int(line[1:]); t_end = t
        elif body and line and line[0] in '01' and line[1:] in ids:
            ch[ids[line[1:]]].append((t, int(line[0])))
    return ch, t_end


def level_at(edges, t):
    v = 0
    for te, ve in edges:
        if te > t:
            break
        v = ve
    return v


def decode(scl, sda):
    """[{'start','stop','bytes':[(байт, ack)], 'restart':[індекси байтів після Sr]}]"""
    ev = sorted([(t, 'c', v) for t, v in scl] + [(t, 'd', v) for t, v in sda], key=lambda e: (e[0], e[1] == 'c'))
    c = d = 1
    out, cur, bits = [], None, []
    for t, k, v in ev:
        if k == 'd':
            if c == 1 and d == 1 and v == 0:          # START або повторний START
                if cur is None:
                    cur = {'start': t, 'bytes': [], 'restart': []}
                else:
                    cur['restart'].append(len(cur['bytes']))
                bits = []
            elif c == 1 and d == 0 and v == 1 and cur is not None:   # STOP
                cur['stop'] = t
                out.append(cur)
                cur, bits = None, []
            d = v
        else:
            if v == 1 and c == 0 and cur is not None:  # фронт SCL: читаємо біт
                bits.append(d)
                if len(bits) == 9:
                    b = 0
                    for x in bits[:8]:
                        b = (b << 1) | x
                    cur['bytes'].append((b, bits[8] == 0))
                    bits = []
            c = v
    return out


def main():
    ch, _ = load_vcd(sys.argv[1])
    dec = decode(ch['I2C1_SCL_PB6'], ch['I2C1_SDA_PB9'])
    sys.path.insert(0, __file__.rsplit('/', 1)[0])
    from make_trace import load_events, transactions
    trs, _ = transactions(load_events(sys.argv[2]))
    ok = bad = nack_addr = 0
    for (t, kind, wr, rd), d in zip(trs, dec):
        exp = [(0x94, True)] + [(b, True) for b in wr]
        if kind == 'read':
            exp += [(0x95, True)] + [(b, j < len(rd) - 1) for j, b in enumerate(rd)]
        if d['bytes'] == exp and (kind == 'read') == bool(d['restart']):
            ok += 1
        else:
            bad += 1
            print('mismatch at %.3f ms: %s vs %s' % (t / 1e6, d['bytes'], exp))
        nack_addr += (not d['bytes'][0][1])
    dur = [d['stop'] - d['start'] for d in dec]
    print('VCD: %d transactions decoded, log: %d; match %d, mismatch %d, address NACK %d'
          % (len(dec), len(trs), ok, bad, nack_addr))
    print('transaction length: write %.1f us, read %.1f us'
          % (min(dur) / 1e3, max(dur) / 1e3))
    regs = {}
    for d in dec:
        b = [x for x, _ in d['bytes']]
        if b[0] == 0x94 and len(b) == 3 and not d['restart']:
            regs[b[1]] = regs.get(b[1], 0) + 1
    print('writes per register: ' + ', '.join('0x%02X:%d' % kv for kv in sorted(regs.items())))


if __name__ == '__main__':
    main()
