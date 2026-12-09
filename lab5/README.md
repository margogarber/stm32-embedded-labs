# Lab5 — Communication interfaces (USART)

Світлодіодами плати керують з ПК через USART3. ПК (PuTTY і USB-TTL конвертор) надсилає один символ, плата виконує дію і відповідає рядком зі станом усіх чотирьох світлодіодів.

Параметри порту: 19200 біт/с, 8 біт даних, без парності, 1 стоп-біт, без керування потоком.

| Клавіша | Дія |
|---|---|
| `1` / `q` | зелений LD4 (PD12) увімкнути / вимкнути |
| `2` / `w` | оранжевий LD3 (PD13) увімкнути / вимкнути |
| `3` / `e` | червоний LD5 (PD14) увімкнути / вимкнути |
| `4` / `r` | синій LD6 (PD15) увімкнути / вимкнути |
| `a` | усі увімкнути |
| `z` | усі вимкнути |
| `h`, `?` | підказка |

Великі літери працюють так само, Enter і пробіл плата пропускає, на інші символи відповідає `unknown`. Приклад відповіді:

```
1: GREEN on   G:1 O:0 R:0 B:0
```

## Підключення

| Конвертор USB-TTL | Плата |
|---|---|
| RX | PD8 (USART3_TX) |
| TX | PD9 (USART3_RX) |
| GND | GND |

Конвертор має бути на 3,3 В. У PuTTY: Connection type Serial, порт конвертора, Speed 19200, у Connection → Serial: Data bits 8, Stop bits 1, Parity None, Flow control None.

## Як працює

- USART3 на шині APB1, PCLK1 = 42 МГц. HAL записує в BRR 0x88B (USARTDIV = 136,6875), реальна швидкість 42 000 000 / 2187 = 19 204,4 біт/с, на 0,02 % більше за 19200.
- PD8 і PD9 в режимі альтернативної функції AF7 з підтяжкою до живлення.
- Прийом по одному байту через переривання: `HAL_UART_Receive_IT` → `USART3_IRQHandler` → `HAL_UART_RxCpltCallback`. Callback кладе байт у кільцевий буфер на 32 байти і знову запускає прийом.
- Головний цикл забирає байти з буфера, виконує команду і відповідає через `HAL_UART_Transmit` (опитування TXE). Коли буфер порожній, процесор спить у `__WFI()` до наступного переривання.
- Помилки прийому (переповнення, кадр, шум) ловить `HAL_UART_ErrorCallback`: рахує їх у `rx_errors` і знову вмикає прийом.

Лічильники `rx_count`, `cmd_count`, `unknown_count`, `rx_errors`, `rx_overflow` і маску `led_mask` можна дивитися в CubeIDE у Live Expressions.

## Збірка

STM32CubeIDE: відкрити `lab5.ioc` або імпортувати теку як існуючий проєкт.

```sh
make        # build/lab5.elf
```

## Запуск у Renode

```sh
renode renode/lab5.resc       # у моніторі: runMacro $term, start, далі друкувати клавіші у вікні usart3
```

Щоб керувати з PuTTY, у моніторі `runMacro $putty`, у PuTTY Connection type Raw, host localhost, port 3456.

Прогін за сценарієм без GUI і обробка результатів:

```sh
renode --disable-gui -e 'include @renode/lab5.resc; runMacro $run; q'
python3 renode/make_trace.py traces/lab5_uart_events.csv traces/lab5_regs.txt traces/lab5_uart.vcd
python3 renode/uart_check.py traces/lab5_uart.vcd traces/lab5_uart_events.csv
python3 renode/plot_uart.py traces/lab5_uart.vcd traces/
python3 renode/make_video.py traces/lab5_uart.vcd /tmp/frames
```

Сценарій у `renode/uart_log.py` натискає 19 клавіш з паузою 0,25 с: `1 2 3 4`, `q w e r`, `a`, `z`, `2 4`, `W`, `x`, Enter, потім `13e` підряд без пауз і `z`.

Renode не моделює рівні на PD8 і PD9 і передає байт миттєво. Тому `make_trace.py` будує лінії RX і TX у VCD зі списку байтів журналу: кадр 8N1, біт 52,07 мкс (з BRR, прочитаного після прогону). Файл `traces/lab5_uart.vcd` відкривається в PulseView, декодер UART з параметрами 19200, 8N1 на каналах USART3_RX_PD9 і USART3_TX_PD8.

## Результати

- `traces/lab5_uart.vcd`: PD12–PD15, PD9 (RX), PD8 (TX), 4,55 с.
- `traces/lab5_terminal.txt`: усе, що плата надіслала в термінал.
- `traces/lab5_regs.txt`: регістри USART3, GPIOD, RCC, NVIC після прогону.
- `traces/lab5_*.png`: увесь прогін, одна команда, один кадр, три символи підряд.

`uart_check.py` декодує обидві лінії з VCD незалежно від журналу: 19 кадрів на RX і 775 на TX, усі збігаються з журналом, помилок стоп-біта немає. Після кожної з 18 команд стан світлодіодів у трейсі збігається з рядком, який плата надіслала. Лічильники прошивки: `rx_count=19 cmd_count=17 unknown_count=1 rx_errors=0 rx_overflow=0`.

Регістри після прогону:

| Регістр | Значення | Що означає |
|---|---|---|
| USART3_BRR | 0x0000088B | мантиса 136, дріб 11/16 |
| USART3_CR1 | 0x0000202C | UE, RXNEIE, TE, RE; M = 0, PCE = 0 |
| USART3_CR2 | 0x00000000 | STOP = 00, один стоп-біт |
| USART3_CR3 | 0x00000000 | RTS і CTS вимкнені |
| GPIOD_MODER | 0x550A0000 | PD8, PD9 = 10 (AF), PD12–PD15 = 01 (вихід) |
| GPIOD_AFRH | 0x00000077 | AF7 на PD8 і PD9 |
| GPIOD_PUPDR | 0x00050000 | підтяжка вгору на PD8, PD9 |
| RCC_APB1ENR | 0x10040000 | USART3EN (біт 18), PWREN (біт 28) |
| NVIC_ISER1 | 0x00000080 | дозволене переривання 39, USART3 |

Банер з підказкою після старту — 217 байтів, на 19200 він іде 113 мс. Відповідь на команду — 31 байт, 16,1 мс.

Одна розбіжність із платою: у симуляції передача миттєва, і на вставку `13e` червоний світлодіод горить 0,52 мс, поки не прийде `e`. На платі `HAL_UART_Transmit` чекає, доки піде вся відповідь на `1`, тому `3` виконається через 16 мс після `1`, а `e` ще через 16 мс. Байти при цьому не губляться: вони чекають у кільцевому буфері, у трейсі `rx_overflow=0`.
