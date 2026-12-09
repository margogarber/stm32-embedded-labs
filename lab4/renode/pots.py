# -*- coding: utf-8 -*-
# Renode: керування "потенціометрами" моделі ADC і журнал змінних прошивки.
# Підключається з lab4.resc після trace.py (використовує now_ns і save_vcd).
import struct

bus = self.Machine.SystemBus
mon = self
ADC_TEST = 0x40012000 + 0x3F0

def sym(name):
    return bus.GetSymbolAddress(name)

def set_pot(n, volts):
    # n = 1..3 -> канали ADC1_IN1..IN3 (PA1..PA3)
    bus.WriteDoubleWord(ADC_TEST, n)
    bus.WriteDoubleWord(ADC_TEST + 4, int(round(volts * 1e6)))

def u16(name, i=0):
    return bus.ReadWord(sym(name) + 2 * i)

def u32(name, i=0):
    return bus.ReadDoubleWord(sym(name) + 4 * i)

def f32(name, i=0):
    return struct.unpack('<f', struct.pack('<I', u32(name, i)))[0]

log = []
pots = [0.0, 0.0, 0.0]

def set_all(v1, v2, v3):
    pots[0], pots[1], pots[2] = v1, v2, v3
    set_pot(1, v1); set_pot(2, v2); set_pot(3, v3)

def step(dt=0.02):
    # dt віртуального часу, потім знімок змінних прошивки
    mon.Parse('emulation RunFor "%f"' % dt)
    row = [now_ns() / 1e6, u32('meas_cycles'), u32('vdda_mv'), u16('vref_raw_avg')]
    for i in range(3):
        row += [pots[i], u16('pot_raw_avg', i), u16('pot_raw_min', i), u16('pot_raw_max', i),
                u32('pot_mv', i), f32('pot_volts', i), u16('led_ccr', i)]
    log.append(row)
    return row

def hold(seconds):
    for i in range(int(round(seconds / 0.02))):
        step()

def save_csv(path):
    import os
    if not os.path.isabs(path):
        path = os.path.join(os.environ.get('PWD', '.'), path)
    f = open(path, 'w')
    head = 't_ms,cycles,vdda_mv,vref_raw'
    for i in range(1, 4):
        head += ',u_set%d,raw_avg%d,raw_min%d,raw_max%d,mv%d,volts%d,ccr%d' % (i, i, i, i, i, i, i)
    f.write(head + '\n')
    for r in log:
        f.write(','.join(('%.4f' % x) if isinstance(x, float) else str(x) for x in r) + '\n')
    f.close()
    print('CSV %s: %d rows' % (path, len(log)))

def scenario():
    # 1) як на віддаленому стенді: один потенціометр на PA1, напруга стала
    set_all(1.237, 0.0, 0.0)
    hold(1.0)
    # 2) обертаємо потенціометри: PA1 вгору, PA2 вниз, PA3 туди й назад
    for k in range(13):
        u = 0.25 * k
        u3 = 0.5 * k if k <= 6 else 0.5 * (12 - k)
        set_all(u, 3.0 - u, u3)
        hold(0.4)
    # 3) плавний поворот PA1 від 0 до 3 В за 2 с (крок 20 мс)
    for k in range(101):
        set_all(3.0 * k / 100.0, 1.5, 0.75)
        step()
