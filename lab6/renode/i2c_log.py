# -*- coding: utf-8 -*-
# Renode: журнал Lab6 у віртуальному часі.
#   журнал моделі CS43L22 (кожен виклик з шини I2C і кожна зміна регістра)
#   зміни PD12..PD15 (світлодіоди)
# Далі make_trace.py будує з цього VCD для PulseView, make_audio.py - WAV.
import os

m = self.Machine
mon = self
bus = m.SystemBus
codec = m["sysbus.i2c1.cs43l22"]
leds = ["sysbus.gpioPortD.UserLED", "sysbus.gpioPortD.ledOrange",
        "sysbus.gpioPortD.ledRed", "sysbus.gpioPortD.ledBlue"]
led_events = []   # (t_ms, led, state)

def now_ms():
    return m.ElapsedVirtualTime.TimeElapsed.TotalMilliseconds

def make_led_handler(idx):
    def h(*args):
        led_events.append((now_ms(), idx, 1 if args[-1] else 0))
    return h

for i, p in enumerate(leds):
    m[p].StateChanged += make_led_handler(i)

def run(seconds):
    mon.Parse('emulation RunFor "%f"' % seconds)

recoveries = []   # (t_ms, i2c_errors, i2c_recoveries): коли прошивка перезапускала I2C1

def scenario(seconds, step=0.02):
    # прошивка все робить сама; йдемо кроками по 20 мс і дивимось на лічильник помилок
    t = 0.0
    last = 0
    while t < seconds - 1e-9:
        run(step)
        t += step
        rec = bus.ReadDoubleWord(sym("i2c_recoveries"))
        if rec != last:
            recoveries.append((now_ms(), bus.ReadDoubleWord(sym("i2c_errors")), rec))
            last = rec

def sym(name):
    return bus.GetSymbolAddress(name)

def counters():
    names = ["i2c_writes", "i2c_errors", "i2c_recoveries", "notes_played", "melody_done"]
    vals = [bus.ReadDoubleWord(sym(n)) for n in names]
    line = "  ".join("%s=%d" % (n, v) for n, v in zip(names, vals))
    line += "  chip_id=0x%02X finished=%d" % (bus.ReadByte(sym("chip_id")), bus.ReadByte(sym("finished")))
    print(line)
    return line

REGS = [("I2C1_CR1", 0x40005400), ("I2C1_CR2", 0x40005404), ("I2C1_SR2", 0x40005418),
        ("I2C1_CCR", 0x4000541C), ("I2C1_TRISE", 0x40005420),
        ("GPIOB_MODER", 0x40020400), ("GPIOB_OTYPER", 0x40020404), ("GPIOB_PUPDR", 0x4002040C),
        ("GPIOB_AFRL", 0x40020420), ("GPIOB_AFRH", 0x40020424),
        ("GPIOC_MODER", 0x40020800), ("GPIOC_AFRL", 0x40020820), ("GPIOC_AFRH", 0x40020824),
        ("GPIOD_MODER", 0x40020C00), ("GPIOD_ODR", 0x40020C14),
        ("SPI3_I2SCFGR", 0x40003C1C), ("SPI3_I2SPR", 0x40003C20),
        ("RCC_CR", 0x40023800), ("RCC_PLLCFGR", 0x40023804), ("RCC_CFGR", 0x40023808),
        ("RCC_APB1ENR", 0x40023840), ("RCC_PLLI2SCFGR", 0x40023884)]

CODEC_REGS = [0x01, 0x02, 0x04, 0x05, 0x06, 0x0A, 0x0E, 0x1C, 0x1D, 0x1E, 0x1F,
              0x20, 0x21, 0x22, 0x23, 0x27]

def abspath(path):
    if not os.path.isabs(path):
        path = os.path.join(os.environ.get("PWD", "."), path)
    return path

def save_all(folder):
    folder = abspath(folder)
    codec.SaveLog(os.path.join(folder, "lab6_i2c_events.csv"))
    f = open(os.path.join(folder, "lab6_leds.csv"), "w")
    f.write("t_ms,led,state\n")
    for t, i, s in led_events:
        f.write("%.6f,%d,%d\n" % (t, i, s))
    f.close()
    f = open(os.path.join(folder, "lab6_regs.txt"), "w")
    for n, a in REGS:
        f.write("%-15s 0x%08X  0x%08X\n" % (n, a, bus.ReadDoubleWord(a)))
    f.write("CS43L22:\n")
    for r in CODEC_REGS:
        f.write("  reg 0x%02X = 0x%02X\n" % (r, codec.GetRegister(r)))
    for t, e, r in recoveries:
        f.write("I2C1 recovery seen at %.1f ms (i2c_errors=%d, i2c_recoveries=%d)\n" % (t, e, r))
    f.write(counters() + "\n")
    f.write("virtual time %.3f s\n" % (now_ms() / 1000.0))
    f.close()
