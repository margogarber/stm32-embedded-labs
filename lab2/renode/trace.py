# -*- coding: utf-8 -*-
# Renode: запис змін 4 світлодіодів і кнопки B1 у VCD (віртуальний час)
m = self.Machine
names = [("sysbus.gpioPortD.UserLED", "LED_GREEN_PD12"),
         ("sysbus.gpioPortD.ledOrange", "LED_ORANGE_PD13"),
         ("sysbus.gpioPortD.ledRed", "LED_RED_PD14"),
         ("sysbus.gpioPortD.ledBlue", "LED_BLUE_PD15"),
         ("sysbus.gpioPortA.UserButton", "BUTTON_B1_PA0")]
events = []

def now_us():
    return m.ElapsedVirtualTime.TimeElapsed.TotalMicroseconds

def make_handler(idx):
    def h(*args):
        events.append((now_us(), idx, 1 if args[-1] else 0))
    return h

for i, (path, label) in enumerate(names):
    m[path].StateChanged += make_handler(i)

def save_vcd(path):
    import os
    # Renode міняє робочу теку, тому відносний шлях рахуємо від теки запуску (PWD)
    if not os.path.isabs(path):
        path = os.path.join(os.environ.get('PWD', '.'), path)
    ids = ['!', '"', '#', '$', '%']
    f = open(path, 'w')
    f.write('$date Lab2 Renode trace $end\n$version Renode stm32f4_discovery $end\n$timescale 1us $end\n')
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
    f.write('#%d\n' % int(round(now_us())))
    f.close()
    print('VCD %s: %d events, end %.3f s' % (path, len(events), now_us() / 1e6))
