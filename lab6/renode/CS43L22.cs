// Модель аудіо-ЦАП CS43L22 для Renode: тільки I2C-частина і Beep Generator.
// Звуку Renode не видає, тому модель записує кожен виклик з шини I2C і
// кожну зміну регістра з віртуальним часом у CSV. З цього журналу
// make_trace.py будує трейс SCL/SDA, а make_audio.py - звукову доріжку.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Antmicro.Renode.Core;
using Antmicro.Renode.Logging;
using Antmicro.Renode.Peripherals.I2C;

namespace Antmicro.Renode.Peripherals.Sound
{
    public class CS43L22 : II2CPeripheral, IGPIOReceiver
    {
        public CS43L22(IMachine machine)
        {
            this.machine = machine;
            Reset();
        }

        public void Reset()
        {
            regs = new byte[256];
            // значення після reset з даташита (ті, що читає прошивка)
            regs[0x01] = 0xE3;   // chip ID 11100, ревізія B1
            regs[0x02] = 0x01;   // power down
            regs[0x04] = 0x05;
            regs[0x05] = 0xA0;
            pointer = 0;
            resetHigh = false;
        }

        // PD4 -> RESET. Поки він низький, мікросхема не відповідає
        public void OnGPIO(int number, bool value)
        {
            if(value != resetHigh)
            {
                Add("rst", value ? "1" : "0");
            }
            if(value && !resetHigh)
            {
                var keep = events;
                Reset();
                events = keep;
            }
            resetHigh = value;
        }

        public void Write(byte[] data)
        {
            Add("w", Hex(data));
            if(!resetHigh)
            {
                this.Log(LogLevel.Warning, "запис при RESET = 0, на платі був би NACK");
                return;
            }
            if(data.Length == 0)
            {
                return;
            }
            // перший байт - MAP: біт 7 INCR, біти 6:0 адреса регістра
            incr = (data[0] & 0x80) != 0;
            pointer = data[0] & 0x7F;
            for(var i = 1; i < data.Length; i++)
            {
                SetReg(pointer, data[i]);
                if(incr)
                {
                    pointer = (pointer + 1) & 0x7F;
                }
            }
        }

        public byte[] Read(int count = 1)
        {
            var result = new byte[count];
            for(var i = 0; i < count; i++)
            {
                result[i] = resetHigh ? regs[pointer] : (byte)0xFF;
                if(incr)
                {
                    pointer = (pointer + 1) & 0x7F;
                }
            }
            Add("r", Hex(result));
            return result;
        }

        public void FinishTransmission()
        {
            Add("p", "");
        }

        public void SaveLog(string path)
        {
            File.WriteAllLines(path, new[] { "t_ms,kind,data" }.Concat(events));
        }

        public void ClearLog()
        {
            events.Clear();
        }

        public int EventCount => events.Count;

        public string BeepState
        {
            get
            {
                var mode = regs[0x1E] >> 6;
                var note = regs[0x1C] >> 4;
                return string.Format("power=0x{0:X2} beep={1} note={2} ({3} Hz)", regs[0x02], mode, NoteNames[note], NoteHz[note]);
            }
        }

        public byte GetRegister(int reg)
        {
            return regs[reg & 0xFF];
        }

        private void SetReg(int reg, byte val)
        {
            var old = regs[reg];
            regs[reg] = val;
            Add("reg", string.Format("{0:X2}={1:X2}", reg, val));
            if(reg == 0x1E && (old >> 6) != (val >> 6) || reg == 0x1C && (val >> 4) != (old >> 4) && (regs[0x1E] >> 6) == 3)
            {
                var mode = regs[0x1E] >> 6;
                if(mode == 3)
                {
                    var note = regs[0x1C] >> 4;
                    this.Log(LogLevel.Info, "beep ON  {0} {1} Hz", NoteNames[note], NoteHz[note]);
                }
                else
                {
                    this.Log(LogLevel.Info, "beep OFF");
                }
            }
        }

        private void Add(string kind, string data)
        {
            var t = machine.ElapsedVirtualTime.TimeElapsed.TotalMilliseconds;
            events.Add(string.Format(System.Globalization.CultureInfo.InvariantCulture, "{0:F6},{1},{2}", t, kind, data));
        }

        private static string Hex(byte[] data)
        {
            return string.Join(" ", data.Select(b => b.ToString("X2")));
        }

        private static readonly string[] NoteNames = { "C4", "C5", "D5", "E5", "F5", "G5", "A5", "B5", "C6", "D6", "E6", "F6", "G6", "A6", "B6", "C7" };
        private static readonly string[] NoteHz = { "260.87", "521.74", "585.37", "666.67", "705.88", "774.19", "888.89", "1000.00", "1043.48", "1200.00", "1333.33", "1411.76", "1600.00", "1714.29", "2000.00", "2181.82" };

        private readonly IMachine machine;
        private List<string> events = new List<string>();
        private byte[] regs;
        private int pointer;
        private bool incr;
        private bool resetHigh;
    }
}
