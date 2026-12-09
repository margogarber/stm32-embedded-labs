# -*- coding: utf-8 -*-
# Renode: запис змін 4 світлодіодів у VCD, крок часу 1 нс (віртуальний час)
m = self.Machine
names = [("sysbus.gpioPortD.UserLED", "LED_GREEN_PD12_POT1"),
         ("sysbus.gpioPortD.ledOrange", "LED_ORANGE_PD13_POT2"),
         ("sysbus.gpioPortD.ledRed", "LED_RED_PD14_POT3"),
         ("sysbus.gpioPortD.ledBlue", "LED_BLUE_PD15_MEAS")]
events = []

def now_ns():
    return m.ElapsedVirtualTime.TimeElapsed.TotalMilliseconds * 1e6

def make_handler(idx):
    def h(*args):
        events.append((now_ns(), idx, 1 if args[-1] else 0))
    return h

for i, (path, label) in enumerate(names):
    m[path].StateChanged += make_handler(i)

def save_vcd(path):
    import os
    # Renode міняє робочу теку, тому відносний шлях рахуємо від теки запуску (PWD)
    if not os.path.isabs(path):
        path = os.path.join(os.environ.get('PWD', '.'), path)
    ids = ['!', '"', '#', '$']
    f = open(path, 'w')
    f.write('$date Lab4 Renode trace $end\n$version Renode stm32f4_discovery $end\n$timescale 1ns $end\n')
    f.write('$scope module stm32f407 $end\n')
    for i, (p, label) in enumerate(names):
        f.write('$var wire 1 %s %s $end\n' % (ids[i], label))
    f.write('$upscope $end\n$enddefinitions $end\n#0\n$dumpvars\n')
    for i in range(len(names)):
        f.write('0%s\n' % ids[i])
    f.write('$end\n')
    last = None
    for t, i, v in events:
        t = int(round(t))
        if t != last:
            f.write('#%d\n' % t); last = t
        f.write('%d%s\n' % (v, ids[i]))
    f.write('#%d\n' % int(round(now_ns())))
    f.close()
    print('VCD %s: %d events, end %.3f ms' % (path, len(events), now_ns() / 1e6))
