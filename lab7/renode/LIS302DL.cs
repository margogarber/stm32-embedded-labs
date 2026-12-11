// Модель акселерометра LIS302DL для Renode: SPI-частина і регістри даних.
// У Renode є STM32SPI, але немає LIS302DL, тому модель написана тут.
// Нахил задається кутами Pitch (вперед +, вісь +Y униз) і Roll (вправо +, вісь +X униз),
// з них модель рахує проєкцію g на осі. Кожен байт з шини SPI і кожна зміна CS
// пишуться з віртуальним часом у CSV, з якого make_trace.py будує трейс для PulseView.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Antmicro.Renode.Core;
using Antmicro.Renode.Logging;
using Antmicro.Renode.Peripherals.SPI;

namespace Antmicro.Renode.Peripherals.Sensors
{
    public class LIS302DL : ISPIPeripheral, IGPIOReceiver
    {
        public LIS302DL(IMachine machine)
        {
            this.machine = machine;
            Reset();
        }

        public void Reset()
        {
            regs = new byte[0x40];
            regs[0x0F] = 0x3B;   // WHO_AM_I
            regs[0x20] = 0x07;   // CTRL_REG1 після живлення: PD = 0, осі увімкнені
            csLow = false;
            first = true;
        }

        public double Pitch { get; set; }
        public double Roll { get; set; }
        // шум у LSB, щоб видно було роботу усереднення в прошивці
        public int Noise { get; set; } = 1;

        // PE3 -> CS. Нуль: початок кадру, одиниця: кінець
        public void OnGPIO(int number, bool value)
        {
            var low = !value;
            if(low != csLow)
            {
                Add("cs", low ? "0" : "1");
                if(low)
                {
                    first = true;
                }
            }
            csLow = low;
        }

        public byte Transmit(byte data)
        {
            byte result = 0xFF;   // під час команди SDO у високоімпедансному стані
            if(!csLow)
            {
                Add("x", string.Format("{0:X2} --", data));
                this.Log(LogLevel.Warning, "байт 0x{0:X2} при CS = 1, датчик не слухає", data);
                return result;
            }
            if(first)
            {
                read = (data & 0x80) != 0;
                inc = (data & 0x40) != 0;
                address = data & 0x3F;
                first = false;
            }
            else
            {
                if(read)
                {
                    result = ReadReg(address);
                }
                else
                {
                    WriteReg(address, data);
                }
                if(inc)
                {
                    address = (address + 1) & 0x3F;
                }
            }
            Add("x", string.Format("{0:X2} {1:X2}", data, result));
            return result;
        }

        public void FinishTransmission()
        {
        }

        public void SaveLog(string path)
        {
            File.WriteAllLines(path, new[] { "t_ms,kind,data" }.Concat(events));
        }

        public byte GetRegister(int reg)
        {
            return regs[reg & 0x3F];
        }

        public string State => string.Format("pitch={0:F1} roll={1:F1} X={2} Y={3} Z={4}", Pitch, Roll,
            (sbyte)Axis(0), (sbyte)Axis(1), (sbyte)Axis(2));

        private byte ReadReg(int reg)
        {
            switch(reg)
            {
            case 0x27:   // STATUS_REG: нові дані є завжди
                return (regs[0x20] & 0x40) != 0 ? (byte)0x0F : (byte)0x00;
            case 0x29:
                return Axis(0);
            case 0x2B:
                return Axis(1);
            case 0x2D:
                return Axis(2);
            default:
                return regs[reg];
            }
        }

        private void WriteReg(int reg, byte val)
        {
            if(reg == 0x0F || reg == 0x27 || reg >= 0x28 && reg <= 0x2D)
            {
                this.Log(LogLevel.Warning, "запис у регістр тільки для читання 0x{0:X2}", reg);
                return;
            }
            regs[reg] = val;
            Add("reg", string.Format("{0:X2}={1:X2}", reg, val));
            this.Log(LogLevel.Info, "reg 0x{0:X2} = 0x{1:X2}", reg, val);
        }

        // 0: X, 1: Y, 2: Z. Датчик міряє -g у своїх осях, 18 мг на одиницю
        private byte Axis(int n)
        {
            if((regs[0x20] & 0x40) == 0 || (regs[0x20] & (1 << n)) == 0)
            {
                return 0;   // power down або вісь вимкнена
            }
            var p = Pitch * Math.PI / 180.0;
            var r = Roll * Math.PI / 180.0;
            double g;
            if(n == 0)
            {
                g = -Math.Sin(r) * Math.Cos(p);
            }
            else if(n == 1)
            {
                g = -Math.Sin(p);
            }
            else
            {
                g = Math.Cos(p) * Math.Cos(r);
            }
            var v = (int)Math.Round(g * 1000.0 / 18.0) + (Noise > 0 ? rnd.Next(-Noise, Noise + 1) : 0);
            v = Math.Max(-128, Math.Min(127, v));
            return (byte)(sbyte)v;
        }

        private void Add(string kind, string data)
        {
            var t = machine.ElapsedVirtualTime.TimeElapsed.TotalMilliseconds;
            events.Add(string.Format(System.Globalization.CultureInfo.InvariantCulture, "{0:F6},{1},{2}", t, kind, data));
        }

        private readonly IMachine machine;
        private readonly Random rnd = new Random(7);
        private readonly List<string> events = new List<string>();
        private byte[] regs;
        private bool csLow;
        private bool first;
        private bool read;
        private bool inc;
        private int address;
    }
}
