# -*- coding: utf-8 -*-
# Проста модель ADC1 STM32F407 для Renode (у stm32f4.repl ADC немає).
# Підключення в lab4.resc:  machine PyDevFromFile @renode/adc_model.py 0x40012000 0x400 True "adc"
#
# Що вміє: одиночне перетворення регулярного каналу з SQR3[4:0] за записом
# CR2.SWSTART при ADON = 1. Результат одразу в DR, у SR ставляться EOC і STRT.
# Читання DR скидає EOC, запис у SR скидає біти, записані нулями (rc_w0).
# Час перетворення не моделюється: EOC з'являється відразу.
#
# Тестові регістри (на кристалі їх немає, адреси в зарезервованій зоні):
#   0x3F0  CH    номер каналу, який задаємо
#   0x3F4  UV    напруга на цьому каналі, мкВ
#   0x3F8  NOISE СКВ шуму, сотих LSB (200 = 2 LSB)
#   0x3FC  VDDA  напруга живлення аналогової частини, мВ
#   0x3E0  CNT   лічильник перетворень (тільки читання)

if request.IsInit:
    regs = {}
    for off in (0x00, 0x04, 0x08, 0x0C, 0x10, 0x14, 0x18, 0x1C, 0x20, 0x24,
                0x28, 0x2C, 0x30, 0x34, 0x38, 0x3C, 0x40, 0x44, 0x48, 0x4C,
                0x300, 0x304, 0x308):
        regs[off] = 0
    regs[0x28] = 0x0FFF  # HTR після скидання
    volts = [0.0] * 19
    volts[16] = 0.76     # датчик температури при 25 °C (datasheet: V25 = 0,76 В)
    volts[17] = 1.21     # VREFINT, типове значення
    vdda = 3.0           # на Discovery живлення 3,0 В
    noise = 2.0          # шум у LSB
    sel = 0
    count = 0
    seed = 12345

    def rnd():
        # детермінований LCG, щоб прогони повторювалися
        global seed
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        return seed / 2147483648.0

    def gauss():
        # сума 12 рівномірних мінус 6 ~ N(0, 1)
        s = 0.0
        for i in range(12):
            s += rnd()
        return s - 6.0

    def convert():
        global count
        ch = regs[0x34] & 0x1F
        if ch > 18:
            ch = 18
        code = volts[ch] / vdda * 4095.0 + gauss() * noise
        code = int(round(code))
        if code < 0:
            code = 0
        if code > 4095:
            code = 4095
        res = (regs[0x04] >> 24) & 3        # CR1.RES: 12/10/8/6 біт
        code = code >> (2 * res)
        if regs[0x08] & (1 << 11):          # CR2.ALIGN: ліве вирівнювання
            code = (code << (4 + 2 * res)) & 0xFFFF
        regs[0x4C] = code
        regs[0x00] |= (1 << 1) | (1 << 4)   # EOC, STRT
        count += 1

elif request.IsWrite:
    off = request.Offset
    val = request.Value
    if off == 0x00:
        regs[0x00] &= val                   # rc_w0
    elif off == 0x08:
        if (val & (1 << 30)) and (val & 1):
            regs[0x08] = val & ~(1 << 30)   # SWSTART апаратно скидається
            convert()
        else:
            regs[0x08] = val & ~(1 << 30)
    elif off == 0x3F0:
        sel = val
    elif off == 0x3F4:
        if sel < 19:
            volts[sel] = val / 1000000.0
    elif off == 0x3F8:
        noise = val / 100.0
    elif off == 0x3FC:
        vdda = val / 1000.0
    elif off in regs:
        regs[off] = val

elif request.IsRead:
    off = request.Offset
    if off == 0x4C:
        regs[0x00] &= ~(1 << 1)             # читання DR скидає EOC
        request.Value = regs[0x4C]
    elif off == 0x300:
        # ADC_CSR: копія прапорців ADC1
        request.Value = regs[0x00] & 0x3F
    elif off == 0x3E0:
        request.Value = count
    elif off == 0x3F4:
        request.Value = int(volts[sel] * 1000000) if sel < 19 else 0
    elif off in regs:
        request.Value = regs[off]
    else:
        request.Value = 0
