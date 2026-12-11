# -*- coding: utf-8 -*-
# Renode: сценарій нахилів і журнал Lab7 у віртуальному часі.
#   кути плати змінюються плавно за таблицею PROFILE (крок 20 мс)
#   журнал моделі LIS302DL (кожен байт SPI і кожна зміна CS)
#   зміни PD12..PD15 і змінні прошивки ax_mg, ay_mg, tilt на кожному кроці
# Далі make_trace.py будує з цього VCD для PulseView.
import os

m = self.Machine
mon = self
bus = m.SystemBus
acc = m["sysbus.spi1.lis302dl"]
leds = ["sysbus.gpioPortD.UserLED", "sysbus.gpioPortD.ledOrange",
        "sysbus.gpioPortD.ledRed", "sysbus.gpioPortD.ledBlue"]
led_events = []   # (t_ms, led, state)
samples = []      # (t_ms, pitch, roll, ax, ay, az, tilt)

# (секунда, pitch, roll): вперед, назад, вліво, вправо, по діагоналі, малий нахил 12 град
PROFILE = [(0, 0, 0), (1.5, 0, 0), (3, 30, 0), (4.5, 30, 0), (5.5, 0, 0), (6.5, 0, 0),
           (8, -30, 0), (9.5, -30, 0), (10.5, 0, 0), (11.5, 0, 0),
           (13, 0, -30), (14.5, 0, -30), (15.5, 0, 0), (16.5, 0, 0),
           (18, 0, 30), (19.5, 0, 30), (20.5, 0, 0), (21.5, 0, 0),
           (23, 25, -25), (24.5, 25, -25), (25.5, 0, 0), (26.5, 0, 0),
           (27.5, 12, 0), (29, 12, 0), (30, 0, 0), (31, 0, 0)]


def now_ms():
    return m.ElapsedVirtualTime.TimeElapsed.TotalMilliseconds


def make_led_handler(idx):
    def h(*args):
        led_events.append((now_ms(), idx, 1 if args[-1] else 0))
    return h


for i, p in enumerate(leds):
    m[p].StateChanged += make_led_handler(i)


def sym(name):
    return bus.GetSymbolAddress(name)


def s16(v):
    return v - 0x10000 if v & 0x8000 else v


def angles(t):
    for (t0, p0, r0), (t1, p1, r1) in zip(PROFILE, PROFILE[1:]):
        if t0 <= t <= t1:
            k = (t - t0) / float(t1 - t0)
            return p0 + (p1 - p0) * k, r0 + (r1 - r0) * k
    return PROFILE[-1][1], PROFILE[-1][2]


def scenario(step=0.02):
    t = 0.0
    end = PROFILE[-1][0]
    while t < end - 1e-9:
        p, r = angles(t)
        acc.Pitch = p
        acc.Roll = r
        mon.Parse('emulation RunFor "%f"' % step)
        t += step
        samples.append((now_ms(), p, r, s16(bus.ReadWord(sym("ax_mg"))), s16(bus.ReadWord(sym("ay_mg"))),
                        s16(bus.ReadWord(sym("az_mg"))), bus.ReadByte(sym("tilt"))))


def counters():
    line = "who_am_i=0x%02X chip_type=%d ctrl1_readback=0x%02X spi_frames=%d spi_errors=%d samples=%d" % (
        bus.ReadByte(sym("who_am_i")), bus.ReadDoubleWord(sym("chip_type")), bus.ReadByte(sym("ctrl1_readback")),
        bus.ReadDoubleWord(sym("spi_frames")), bus.ReadDoubleWord(sym("spi_errors")),
        bus.ReadDoubleWord(sym("samples")))
    print(line)
    return line


REGS = [("SPI1_CR1", 0x40013000), ("SPI1_CR2", 0x40013004), ("SPI1_SR", 0x40013008),
        ("GPIOA_MODER", 0x40020000), ("GPIOA_OSPEEDR", 0x40020008), ("GPIOA_AFRL", 0x40020020),
        ("GPIOE_MODER", 0x40021000), ("GPIOE_ODR", 0x40021014),
        ("GPIOD_MODER", 0x40020C00), ("GPIOD_ODR", 0x40020C14),
        ("RCC_CFGR", 0x40023808), ("RCC_AHB1ENR", 0x40023830), ("RCC_APB2ENR", 0x40023844)]


def abspath(path):
    if not os.path.isabs(path):
        path = os.path.join(os.environ.get("PWD", "."), path)
    return path


def save_all(folder):
    folder = abspath(folder)
    acc.SaveLog(os.path.join(folder, "lab7_spi_events.csv"))
    f = open(os.path.join(folder, "lab7_leds.csv"), "w")
    f.write("t_ms,led,state\n")
    for t, i, s in led_events:
        f.write("%.6f,%d,%d\n" % (t, i, s))
    f.close()
    f = open(os.path.join(folder, "lab7_samples.csv"), "w")
    f.write("t_ms,pitch,roll,ax_mg,ay_mg,az_mg,tilt\n")
    for s in samples:
        f.write("%.3f,%.2f,%.2f,%d,%d,%d,%d\n" % s)
    f.close()
    f = open(os.path.join(folder, "lab7_regs.txt"), "w")
    for n, a in REGS:
        f.write("%-15s 0x%08X  0x%08X\n" % (n, a, bus.ReadDoubleWord(a)))
    f.write("LIS302DL:\n")
    for r in [0x0F, 0x20, 0x21, 0x22]:
        f.write("  reg 0x%02X = 0x%02X\n" % (r, acc.GetRegister(r)))
    f.write(counters() + "\n")
    f.write("virtual time %.3f s\n" % (now_ms() / 1000.0))
    f.close()
