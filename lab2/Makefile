# Збірка lab2 без CubeIDE: make  ->  build/lab2.elf
# make AUTO_SWITCH=0  - алгоритми перемикаються тільки кнопкою
# Тулчейн: arm-none-eabi-gcc (можна задати шлях через GCC_PATH)
TARGET   = lab2
BUILD    = build
PREFIX   = $(if $(GCC_PATH),$(GCC_PATH)/,)arm-none-eabi-
CC       = $(PREFIX)gcc
AS       = $(PREFIX)gcc -x assembler-with-cpp
SIZE     = $(PREFIX)size
OBJCOPY  = $(PREFIX)objcopy

C_SOURCES = $(wildcard Core/Src/*.c) $(wildcard Drivers/STM32F4xx_HAL_Driver/Src/*.c)
ASM_SOURCES = Core/Startup/startup_stm32f407vgtx.s

MCU  = -mcpu=cortex-m4 -mthumb -mfpu=fpv4-sp-d16 -mfloat-abi=hard
DEFS = -DUSE_HAL_DRIVER -DSTM32F407xx $(if $(AUTO_SWITCH),-DAUTO_SWITCH=$(AUTO_SWITCH))
INCS = -ICore/Inc -IDrivers/STM32F4xx_HAL_Driver/Inc -IDrivers/STM32F4xx_HAL_Driver/Inc/Legacy \
       -IDrivers/CMSIS/Device/ST/STM32F4xx/Include -IDrivers/CMSIS/Include

CFLAGS  = $(MCU) $(DEFS) $(INCS) -Og -g3 -Wall -fdata-sections -ffunction-sections -std=gnu11
LDFLAGS = $(MCU) -TSTM32F407VGTX_FLASH.ld --specs=nano.specs --specs=nosys.specs \
          -Wl,-Map=$(BUILD)/$(TARGET).map,--cref -Wl,--gc-sections -Wl,--no-warn-rwx-segments

OBJS = $(addprefix $(BUILD)/,$(notdir $(C_SOURCES:.c=.o))) $(addprefix $(BUILD)/,$(notdir $(ASM_SOURCES:.s=.o)))
vpath %.c $(sort $(dir $(C_SOURCES)))
vpath %.s $(sort $(dir $(ASM_SOURCES)))

all: $(BUILD)/$(TARGET).elf $(BUILD)/$(TARGET).bin

$(BUILD)/%.o: %.c | $(BUILD)
	$(CC) -c $(CFLAGS) $< -o $@
$(BUILD)/%.o: %.s | $(BUILD)
	$(AS) -c $(MCU) $< -o $@
$(BUILD)/$(TARGET).elf: $(OBJS)
	$(CC) $(OBJS) $(LDFLAGS) -o $@
	$(SIZE) $@
$(BUILD)/%.bin: $(BUILD)/%.elf
	$(OBJCOPY) -O binary $< $@
$(BUILD):
	mkdir -p $@

.PHONY: all
