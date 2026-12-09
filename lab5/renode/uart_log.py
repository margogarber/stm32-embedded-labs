# -*- coding: utf-8 -*-
# Renode: журнал подій Lab5 у віртуальному часі.
#   rx  - байт, який "ПК" поклав у USART3 (те, що на платі прийшло б на PD9)
#   tx  - байт, який прошивка записала в USART3_DR (на платі пішов би з PD8)
#   led - зміна стану PD12..PD15
# Підсумковий CSV переводить у VCD скрипт make_trace.py.
import os

m = self.Machine
mon = self
uart = m["sysbus.usart3"]
bus = m.SystemBus
leds = ["sysbus.gpioPortD.UserLED", "sysbus.gpioPortD.ledOrange",
        "sysbus.gpioPortD.ledRed", "sysbus.gpioPortD.ledBlue"]
events = []          # (t_ns, kind, value)
tx_text = []         # усе, що прошивка надіслала, для термінала у відео

def now_ns():
    return m.ElapsedVirtualTime.TimeElapsed.TotalMilliseconds * 1e6

def on_tx(ch):
    events.append((now_ns(), "tx", int(ch)))
    tx_text.append(int(ch))

uart.CharReceived += on_tx

def make_led_handler(idx):
    def h(*args):
        events.append((now_ns(), "led%d" % idx, 1 if args[-1] else 0))
    return h

for i, p in enumerate(leds):
    m[p].StateChanged += make_led_handler(i)

def run(seconds):
    mon.Parse('emulation RunFor "%f"' % seconds)

def key(ch, pause=0.25):
    # одна клавіша в PuTTY, потім пауза, як у людини
    c = ord(ch) if isinstance(ch, str) else ch
    events.append((now_ns(), "rx", c))
    uart.WriteChar(c)
    run(pause)

def paste(text, pause=0.4):
    # кілька символів підряд, з інтервалом одного кадру 19200 8N1 (10 біт = 0,52 мс)
    for ch in text:
        events.append((now_ns(), "rx", ord(ch)))
        uart.WriteChar(ord(ch))
        run(10.0 / 19200)
    run(pause)

def sym(name):
    return bus.GetSymbolAddress(name)

def counters():
    names = ["rx_count", "cmd_count", "unknown_count", "rx_errors", "rx_overflow"]
    vals = [bus.ReadDoubleWord(sym(n)) for n in names]
    vals.append(bus.ReadByte(sym("led_mask")))
    line = "  ".join("%s=%d" % (n, v) for n, v in zip(names + ["led_mask"], vals))
    print(line)
    return line

REGS = [("USART3_SR", 0x40004800), ("USART3_BRR", 0x40004808), ("USART3_CR1", 0x4000480C),
        ("USART3_CR2", 0x40004810), ("USART3_CR3", 0x40004814), ("GPIOD_MODER", 0x40020C00),
        ("GPIOD_PUPDR", 0x40020C0C), ("GPIOD_ODR", 0x40020C14), ("GPIOD_AFRH", 0x40020C24),
        ("RCC_APB1ENR", 0x40023840), ("NVIC_ISER1", 0xE000E104)]

def save_regs(path):
    # регістри після прогону і лічильники прошивки, у текстовий файл
    if not os.path.isabs(path):
        path = os.path.join(os.environ.get("PWD", "."), path)
    f = open(path, "w")
    for n, a in REGS:
        f.write("%-12s 0x%08X  0x%08X\n" % (n, a, bus.ReadDoubleWord(a)))
    f.write(counters() + "\n")
    f.close()

def save_csv(path):
    if not os.path.isabs(path):
        path = os.path.join(os.environ.get("PWD", "."), path)
    f = open(path, "w")
    f.write("t_ns,kind,value\n")
    for t, k, v in events:
        f.write("%d,%s,%d\n" % (int(round(t)), k, v))
    f.write("%d,end,0\n" % int(round(now_ns())))
    f.close()
    print("CSV %s: %d events, end %.3f ms" % (path, len(events), now_ns() / 1e6))

def save_terminal(path):
    if not os.path.isabs(path):
        path = os.path.join(os.environ.get("PWD", "."), path)
    open(path, "wb").write(bytearray(tx_text))

def scenario():
    run(0.2)                      # старт, банер з підказкою
    for ch in "1234":             # по черзі вмикаємо зелений, оранжевий, червоний, синій
        key(ch)
    for ch in "qwer":             # і по черзі вимикаємо
        key(ch)
    key("a")                      # усі разом
    key("z")
    key("2"); key("4")            # оранжевий і синій
    key("W")                      # велика літера (Caps Lock), вимикає оранжевий
    key("x")                      # невідома клавіша
    key("\r", 0.15)               # Enter пропускається без відповіді
    paste("13e")                  # три символи підряд без паузи
    key("z", 0.3)
