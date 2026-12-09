# STM32 Embedded labs

Лабораторні роботи з курсу «Технології програмування C/Embedded», КПІ ФІОТ.
Гарбєр Маргарита, група ІА-з41, варіант 4.

Плата: STM32F407G-DISC1 (STM32F407VG). Код перевіряю в симуляторі Renode (платформа `stm32f4_discovery`), він же без змін збирається і прошивається на справжню плату.

| Тека | Робота |
|---|---|
| [lab1](lab1) | Hello World: гірлянда на 4 світлодіодах |
| lab2 | LEDs, Buttons, Interrupts |
| lab3 | Timers |
| lab4 | ADC |
| lab5 | USART |
| lab6 | I2C |
| lab7 | SPI |

Кожна лаба має однакову структуру: проєкт CubeIDE (`.ioc`, `Core/`, `Drivers/`), `Makefile` для збірки з консолі, `renode/` зі скриптами симулятора, `traces/` з трейсами і `README.md` з поясненням.
