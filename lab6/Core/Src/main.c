/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : main.c
  * @brief          : Lab6 - Communication interfaces (I2C).
  *                   Плата керує аудіо-ЦАП CS43L22 по I2C1 і грає ноти
  *                   вбудованим Beep Generator у навушники (роз'єм 3,5 мм).
  ******************************************************************************
  * Плата: STM32F407G-DISC1 (STM32F407VG), HAL.
  * I2C1: PB6 SCL, PB9 SDA, 100 кГц, адреса CS43L22 0x94 (7 біт: 0x4A).
  * PD4: RESET CS43L22. I2S3 (PC7 MCK, PC10 SCK, PC12 SD, PA4 WS) тільки дає
  * тактування на MCLK, даних по I2S не передаємо.
  * Порядок: 16 нот генератора знизу вгору, потім мелодія 3 рази, далі тиша.
  * Світлодіоди: нота горить одним з чотирьох LED, після кінця горить зелений,
  * помилка I2C - блимає червоний.
  ******************************************************************************
  */
/* USER CODE END Header */
/* Includes ------------------------------------------------------------------*/
#include "main.h"

/* Private includes ----------------------------------------------------------*/
/* USER CODE BEGIN Includes */

/* USER CODE END Includes */

/* Private typedef -----------------------------------------------------------*/
/* USER CODE BEGIN PTD */
/* Ноти, які вміє Beep Generator: код іде в біти FREQ[3:0] регістра 0x1C */
typedef enum
{
  NOTE_C4 = 0,   /*  260,87 Гц */
  NOTE_C5,       /*  521,74 Гц */
  NOTE_D5,       /*  585,37 Гц */
  NOTE_E5,       /*  666,67 Гц */
  NOTE_F5,       /*  705,88 Гц */
  NOTE_G5,       /*  774,19 Гц */
  NOTE_A5,       /*  888,89 Гц */
  NOTE_B5,       /* 1000,00 Гц */
  NOTE_C6,       /* 1043,48 Гц */
  NOTE_D6,       /* 1200,00 Гц */
  NOTE_E6,       /* 1333,33 Гц */
  NOTE_F6,       /* 1411,76 Гц */
  NOTE_G6,       /* 1600,00 Гц */
  NOTE_A6,       /* 1714,29 Гц */
  NOTE_B6,       /* 2000,00 Гц */
  NOTE_C7,       /* 2181,82 Гц */
  NOTE_COUNT,
  NOTE_REST = 0xFF  /* пауза */
} note_t;

typedef struct
{
  uint8_t note;   /* note_t */
  uint8_t len;    /* тривалість у чвертях */
} melody_step_t;
/* USER CODE END PTD */

/* Private define ------------------------------------------------------------*/
/* USER CODE BEGIN PD */
#define CS43L22_ADDR        0x94U   /* 0x4A << 1, вивід AD0 на платі підтягнутий до землі */
#define I2C_TIMEOUT_MS      10U

/* регістри CS43L22 */
#define REG_ID              0x01U   /* Chip I.D. and Revision, читається 0xE3 */
#define REG_POWER_CTL1      0x02U   /* 0x01 вимкнено, 0x9E увімкнено */
#define REG_POWER_CTL2      0x04U   /* які виходи живити */
#define REG_CLOCKING        0x05U
#define REG_INTERFACE1      0x06U
#define REG_ANALOG_ZC_SR    0x0AU
#define REG_MISC_CTL        0x0EU
#define REG_BEEP_FREQ_ON    0x1CU   /* FREQ[7:4] нота, ONTIME[3:0] */
#define REG_BEEP_VOL_OFF    0x1DU   /* OFFTIME[7:5], BEEPVOL[4:0] */
#define REG_BEEP_TONE_CFG   0x1EU   /* BEEP[7:6] режим генератора */
#define REG_TONE_CTL        0x1FU
#define REG_MASTER_A_VOL    0x20U
#define REG_MASTER_B_VOL    0x21U
#define REG_HP_A_VOL        0x22U
#define REG_HP_B_VOL        0x23U
#define REG_LIMIT_CTL1      0x27U

#define CS43L22_ID_MASK     0xF8U
#define CS43L22_CHIP_ID     0xE0U   /* 11100b у бітах 7:3 */

#define BEEP_OFF            0x00U   /* BEEP = 00 */
#define BEEP_CONTINUOUS     0xC0U   /* BEEP = 11: звучить, поки не вимкнемо */
#define BEEP_VOL            0x00U   /* -6 дБ відносно повної шкали, OFFTIME не використовуємо */

#define QUARTER_MS          300U    /* чверть у мелодії, 100 ударів за хвилину */
#define NOTE_GAP_MS         40U     /* тиша між сусідніми нотами */
#define SCALE_NOTE_MS       250U    /* одна нота гами */
#define MELODY_REPEATS      3U
#define REPEAT_PAUSE_MS     800U
/* USER CODE END PD */

/* Private macro -------------------------------------------------------------*/
/* USER CODE BEGIN PM */
#define ARRAY_LEN(a) (sizeof(a) / sizeof((a)[0]))
/* USER CODE END PM */

/* Private variables ---------------------------------------------------------*/
I2C_HandleTypeDef hi2c1;

I2S_HandleTypeDef hi2s3;

/* USER CODE BEGIN PV */
static const char *const note_names[NOTE_COUNT] =
{
  "C4", "C5", "D5", "E5", "F5", "G5", "A5", "B5",
  "C6", "D6", "E6", "F6", "G6", "A6", "B6", "C7"
};

/* "Twinkle, Twinkle, Little Star" у до мажорі, усі ноти є в генераторі */
static const melody_step_t melody[] =
{
  {NOTE_C5, 1}, {NOTE_C5, 1}, {NOTE_G5, 1}, {NOTE_G5, 1}, {NOTE_A5, 1}, {NOTE_A5, 1}, {NOTE_G5, 2},
  {NOTE_F5, 1}, {NOTE_F5, 1}, {NOTE_E5, 1}, {NOTE_E5, 1}, {NOTE_D5, 1}, {NOTE_D5, 1}, {NOTE_C5, 2},
  {NOTE_G5, 1}, {NOTE_G5, 1}, {NOTE_F5, 1}, {NOTE_F5, 1}, {NOTE_E5, 1}, {NOTE_E5, 1}, {NOTE_D5, 2},
  {NOTE_G5, 1}, {NOTE_G5, 1}, {NOTE_F5, 1}, {NOTE_F5, 1}, {NOTE_E5, 1}, {NOTE_E5, 1}, {NOTE_D5, 2},
  {NOTE_C5, 1}, {NOTE_C5, 1}, {NOTE_G5, 1}, {NOTE_G5, 1}, {NOTE_A5, 1}, {NOTE_A5, 1}, {NOTE_G5, 2},
  {NOTE_F5, 1}, {NOTE_F5, 1}, {NOTE_E5, 1}, {NOTE_E5, 1}, {NOTE_D5, 1}, {NOTE_D5, 1}, {NOTE_C5, 2},
};

static const uint16_t led_pins[4] = {LD4_GREEN_Pin, LD3_ORANGE_Pin, LD5_RED_Pin, LD6_BLUE_Pin};

/* стан для Live Expressions у CubeIDE і для скрипта Renode */
volatile uint8_t  chip_id;          /* прочитаний регістр 0x01 */
volatile uint32_t i2c_writes;       /* успішні записи в регістри */
volatile uint32_t i2c_errors;       /* відповіді HAL, відмінні від HAL_OK */
volatile uint32_t i2c_recoveries;   /* скільки разів перезапускали I2C1 після тайм-ауту */
volatile uint32_t notes_played;
volatile uint32_t melody_done;      /* скільки разів мелодія дограла до кінця */
volatile uint8_t  current_note = NOTE_REST;
volatile uint8_t  finished;         /* 1: усе зіграно, кодек вимкнено */
/* USER CODE END PV */

/* Private function prototypes -----------------------------------------------*/
void SystemClock_Config(void);
static void MX_GPIO_Init(void);
static void MX_I2C1_Init(void);
static void MX_I2S3_Init(void);
/* USER CODE BEGIN PFP */
static void i2c_recover(void);
static HAL_StatusTypeDef cs43l22_write(uint8_t reg, uint8_t val);
static HAL_StatusTypeDef cs43l22_read(uint8_t reg, uint8_t *val);
static void cs43l22_init(void);
static void cs43l22_power_down(void);
static void play_note(uint8_t note, uint32_t ms);
static void play_scale(void);
static void play_melody(void);
/* USER CODE END PFP */

/* Private user code ---------------------------------------------------------*/
/* USER CODE BEGIN 0 */

/* Після тайм-ауту I2C1 може лишитися в стані BUSY (MSL = 1, BUSY = 1), і тоді всі
   наступні виклики HAL повертають HAL_BUSY. Даємо STOP і заново ініціалізуємо модуль. */
static void i2c_recover(void)
{
  i2c_recoveries++;
  SET_BIT(hi2c1.Instance->CR1, I2C_CR1_STOP);
  HAL_I2C_DeInit(&hi2c1);
  if (HAL_I2C_Init(&hi2c1) != HAL_OK)
  {
    Error_Handler();
  }
}

/* Один регістр за транзакцію: START, 0x94, адреса регістра, значення, STOP.
   Якщо не вийшло, перезапускаємо I2C1 і пробуємо ще раз */
static HAL_StatusTypeDef cs43l22_write(uint8_t reg, uint8_t val)
{
  HAL_StatusTypeDef st = HAL_I2C_Mem_Write(&hi2c1, CS43L22_ADDR, reg, I2C_MEMADD_SIZE_8BIT,
                                           &val, 1, I2C_TIMEOUT_MS);
  if (st != HAL_OK)
  {
    i2c_errors++;
    i2c_recover();
    st = HAL_I2C_Mem_Write(&hi2c1, CS43L22_ADDR, reg, I2C_MEMADD_SIZE_8BIT, &val, 1, I2C_TIMEOUT_MS);
  }
  if (st == HAL_OK)
  {
    i2c_writes++;
  }
  else
  {
    i2c_errors++;
  }
  return st;
}

/* START, 0x94, адреса регістра, повторний START, 0x95, байт з NACK, STOP */
static HAL_StatusTypeDef cs43l22_read(uint8_t reg, uint8_t *val)
{
  HAL_StatusTypeDef st = HAL_I2C_Mem_Read(&hi2c1, CS43L22_ADDR, reg, I2C_MEMADD_SIZE_8BIT,
                                          val, 1, I2C_TIMEOUT_MS);
  if (st != HAL_OK)
  {
    i2c_errors++;
  }
  return st;
}

/* Запуск кодека за даташитом CS43L22 (розд. 4.9 і 4.11) і прикладом BSP від ST */
static void cs43l22_init(void)
{
  uint8_t id = 0;
  uint8_t r32 = 0;

  /* RESET тримаємо низьким, потім відпускаємо */
  HAL_GPIO_WritePin(AUDIO_RST_GPIO_Port, AUDIO_RST_Pin, GPIO_PIN_RESET);
  HAL_Delay(5);
  HAL_GPIO_WritePin(AUDIO_RST_GPIO_Port, AUDIO_RST_Pin, GPIO_PIN_SET);
  HAL_Delay(5);

  if (cs43l22_read(REG_ID, &id) != HAL_OK || (id & CS43L22_ID_MASK) != CS43L22_CHIP_ID)
  {
    Error_Handler();   /* мікросхема не відповіла або це не CS43L22 */
  }
  chip_id = id;

  cs43l22_write(REG_POWER_CTL1, 0x01);     /* поки що вимкнено */

  /* обов'язкова послідовність з розд. 4.11 даташита */
  cs43l22_write(0x00, 0x99);
  cs43l22_write(0x47, 0x80);
  cs43l22_read(0x32, &r32);
  cs43l22_write(0x32, (uint8_t)(r32 | 0x80U));
  cs43l22_write(0x32, (uint8_t)(r32 & 0x7FU));
  cs43l22_write(0x00, 0x00);

  cs43l22_write(REG_POWER_CTL2, 0xAF);     /* навушники A і B увімкнені, динамік вимкнений */
  cs43l22_write(REG_CLOCKING, 0x81);       /* автовизначення швидкості, MCLK / 2 */
  cs43l22_write(REG_INTERFACE1, 0x04);     /* slave, формат I2S, 16 біт */
  cs43l22_write(REG_MASTER_A_VOL, 0xEC);   /* -10 дБ, крок 0,5 дБ */
  cs43l22_write(REG_MASTER_B_VOL, 0xEC);
  cs43l22_write(REG_HP_A_VOL, 0x00);       /* 0 дБ */
  cs43l22_write(REG_HP_B_VOL, 0x00);
  cs43l22_write(REG_ANALOG_ZC_SR, 0x00);   /* без плавного наростання гучності */
  cs43l22_write(REG_MISC_CTL, 0x04);
  cs43l22_write(REG_LIMIT_CTL1, 0x00);
  cs43l22_write(REG_TONE_CTL, 0x0F);

  cs43l22_write(REG_BEEP_VOL_OFF, BEEP_VOL);
  cs43l22_write(REG_BEEP_TONE_CFG, BEEP_OFF);

  cs43l22_write(REG_POWER_CTL1, 0x9E);     /* вмикаємо, MCLK уже йде з I2S3 */
  HAL_Delay(10);
}

static void cs43l22_power_down(void)
{
  cs43l22_write(REG_BEEP_TONE_CFG, BEEP_OFF);
  cs43l22_write(REG_POWER_CTL1, 0x9F);     /* power down */
}

/* Нота звучить ms мінус коротка тиша в кінці, щоб однакові ноти не зливалися */
static void play_note(uint8_t note, uint32_t ms)
{
  if (note != NOTE_REST)
  {
    current_note = note;
    HAL_GPIO_WritePin(GPIOD, led_pins[note & 3U], GPIO_PIN_SET);
    cs43l22_write(REG_BEEP_FREQ_ON, (uint8_t)(note << 4));
    cs43l22_write(REG_BEEP_TONE_CFG, BEEP_CONTINUOUS);
    HAL_Delay(ms - NOTE_GAP_MS);
    cs43l22_write(REG_BEEP_TONE_CFG, BEEP_OFF);
    HAL_GPIO_WritePin(GPIOD, led_pins[note & 3U], GPIO_PIN_RESET);
    current_note = NOTE_REST;
    notes_played++;
    HAL_Delay(NOTE_GAP_MS);
  }
  else
  {
    HAL_Delay(ms);
  }
}

/* Усі 16 нот генератора від C4 до C7 */
static void play_scale(void)
{
  for (uint8_t n = 0; n < NOTE_COUNT; n++)
  {
    play_note(n, SCALE_NOTE_MS);
  }
}

static void play_melody(void)
{
  for (uint32_t i = 0; i < ARRAY_LEN(melody); i++)
  {
    play_note(melody[i].note, melody[i].len * QUARTER_MS);
  }
}
/* USER CODE END 0 */

/**
  * @brief  The application entry point.
  * @retval int
  */
int main(void)
{

  /* USER CODE BEGIN 1 */
  (void)note_names;   /* назви нот для дебагера: note_names[current_note] */
  /* USER CODE END 1 */

  /* MCU Configuration--------------------------------------------------------*/

  /* Reset of all peripherals, Initializes the Flash interface and the Systick. */
  HAL_Init();

  /* USER CODE BEGIN Init */

  /* USER CODE END Init */

  /* Configure the system clock */
  SystemClock_Config();

  /* USER CODE BEGIN SysInit */

  /* USER CODE END SysInit */

  /* Initialize all configured peripherals */
  MX_GPIO_Init();
  MX_I2C1_Init();
  MX_I2S3_Init();
  /* USER CODE BEGIN 2 */
  /* вмикаємо I2S3: у режимі master він одразу видає MCLK, SCK і WS, у лінії SD нулі */
  SPI3->DR = 0;
  __HAL_I2S_ENABLE(&hi2s3);

  cs43l22_init();

  play_scale();
  HAL_Delay(REPEAT_PAUSE_MS);

  for (uint32_t rep = 0; rep < MELODY_REPEATS; rep++)
  {
    play_melody();
    melody_done++;
    HAL_Delay(REPEAT_PAUSE_MS);
  }

  /* мелодія зіграла тричі, більше нічого не граємо */
  cs43l22_power_down();
  finished = 1;
  HAL_GPIO_WritePin(LD4_GREEN_GPIO_Port, LD4_GREEN_Pin, GPIO_PIN_SET);
  /* USER CODE END 2 */

  /* Infinite loop */
  /* USER CODE BEGIN WHILE */
  while (1)
  {
    /* USER CODE END WHILE */

    /* USER CODE BEGIN 3 */
    __WFI();  /* роботи більше немає, процесор спить між тіками SysTick */
  }
  /* USER CODE END 3 */
}

/**
  * @brief System Clock Configuration
  * @retval None
  */
void SystemClock_Config(void)
{
  RCC_OscInitTypeDef RCC_OscInitStruct = {0};
  RCC_ClkInitTypeDef RCC_ClkInitStruct = {0};
  RCC_PeriphCLKInitTypeDef PeriphClkInitStruct = {0};

  /** Configure the main internal regulator output voltage
  */
  __HAL_RCC_PWR_CLK_ENABLE();
  __HAL_PWR_VOLTAGESCALING_CONFIG(PWR_REGULATOR_VOLTAGE_SCALE1);

  /** Initializes the RCC Oscillators according to the specified parameters
  * in the RCC_OscInitTypeDef structure.
  */
  RCC_OscInitStruct.OscillatorType = RCC_OSCILLATORTYPE_HSE;
  RCC_OscInitStruct.HSEState = RCC_HSE_ON;
  RCC_OscInitStruct.PLL.PLLState = RCC_PLL_ON;
  RCC_OscInitStruct.PLL.PLLSource = RCC_PLLSOURCE_HSE;
  RCC_OscInitStruct.PLL.PLLM = 8;
  RCC_OscInitStruct.PLL.PLLN = 336;
  RCC_OscInitStruct.PLL.PLLP = RCC_PLLP_DIV2;
  RCC_OscInitStruct.PLL.PLLQ = 7;
  if (HAL_RCC_OscConfig(&RCC_OscInitStruct) != HAL_OK)
  {
    Error_Handler();
  }

  /** Initializes the CPU, AHB and APB buses clocks
  */
  RCC_ClkInitStruct.ClockType = RCC_CLOCKTYPE_HCLK|RCC_CLOCKTYPE_SYSCLK
                              |RCC_CLOCKTYPE_PCLK1|RCC_CLOCKTYPE_PCLK2;
  RCC_ClkInitStruct.SYSCLKSource = RCC_SYSCLKSOURCE_PLLCLK;
  RCC_ClkInitStruct.AHBCLKDivider = RCC_SYSCLK_DIV1;
  RCC_ClkInitStruct.APB1CLKDivider = RCC_HCLK_DIV4;
  RCC_ClkInitStruct.APB2CLKDivider = RCC_HCLK_DIV2;

  if (HAL_RCC_ClockConfig(&RCC_ClkInitStruct, FLASH_LATENCY_5) != HAL_OK)
  {
    Error_Handler();
  }

  /** Initializes the peripherals clock
  */
  PeriphClkInitStruct.PeriphClockSelection = RCC_PERIPHCLK_I2S;
  PeriphClkInitStruct.PLLI2S.PLLI2SN = 258;
  PeriphClkInitStruct.PLLI2S.PLLI2SR = 3;
  if (HAL_RCCEx_PeriphCLKConfig(&PeriphClkInitStruct) != HAL_OK)
  {
    Error_Handler();
  }
  /* USER CODE BEGIN SysClock 1 */
  /* PLLI2S: 8 МГц / 8 * 258 / 3 = 86 МГц на I2S3 */
  /* USER CODE END SysClock 1 */
}

/**
  * @brief I2C1 Initialization Function
  * @param None
  * @retval None
  */
static void MX_I2C1_Init(void)
{

  /* USER CODE BEGIN I2C1_Init 0 */
  /* PCLK1 = 42 МГц, стандартний режим 100 кГц:
     CR2.FREQ = 42, CCR = 42 МГц / (2 * 100 кГц) = 210, TRISE = 42 + 1 = 43 */
  /* USER CODE END I2C1_Init 0 */

  /* USER CODE BEGIN I2C1_Init 1 */

  /* USER CODE END I2C1_Init 1 */
  hi2c1.Instance = I2C1;
  hi2c1.Init.ClockSpeed = 100000;
  hi2c1.Init.DutyCycle = I2C_DUTYCYCLE_2;
  hi2c1.Init.OwnAddress1 = 0;
  hi2c1.Init.AddressingMode = I2C_ADDRESSINGMODE_7BIT;
  hi2c1.Init.DualAddressMode = I2C_DUALADDRESS_DISABLE;
  hi2c1.Init.OwnAddress2 = 0;
  hi2c1.Init.GeneralCallMode = I2C_GENERALCALL_DISABLE;
  hi2c1.Init.NoStretchMode = I2C_NOSTRETCH_DISABLE;
  if (HAL_I2C_Init(&hi2c1) != HAL_OK)
  {
    Error_Handler();
  }
  /* USER CODE BEGIN I2C1_Init 2 */

  /* USER CODE END I2C1_Init 2 */

}

/**
  * @brief I2S3 Initialization Function
  * @param None
  * @retval None
  */
static void MX_I2S3_Init(void)
{

  /* USER CODE BEGIN I2S3_Init 0 */
  /* 48 кГц з MCLK: I2SDIV = 3, ODD = 1, Fs = 86 МГц / (256 * 7) = 47 991 Гц, MCLK = 12,29 МГц */
  /* USER CODE END I2S3_Init 0 */

  /* USER CODE BEGIN I2S3_Init 1 */

  /* USER CODE END I2S3_Init 1 */
  hi2s3.Instance = SPI3;
  hi2s3.Init.Mode = I2S_MODE_MASTER_TX;
  hi2s3.Init.Standard = I2S_STANDARD_PHILIPS;
  hi2s3.Init.DataFormat = I2S_DATAFORMAT_16B;
  hi2s3.Init.MCLKOutput = I2S_MCLKOUTPUT_ENABLE;
  hi2s3.Init.AudioFreq = I2S_AUDIOFREQ_48K;
  hi2s3.Init.CPOL = I2S_CPOL_LOW;
  hi2s3.Init.ClockSource = I2S_CLOCK_PLL;
  hi2s3.Init.FullDuplexMode = I2S_FULLDUPLEXMODE_DISABLE;
  if (HAL_I2S_Init(&hi2s3) != HAL_OK)
  {
    Error_Handler();
  }
  /* USER CODE BEGIN I2S3_Init 2 */

  /* USER CODE END I2S3_Init 2 */

}

/**
  * @brief GPIO Initialization Function
  * @param None
  * @retval None
  */
static void MX_GPIO_Init(void)
{
  GPIO_InitTypeDef GPIO_InitStruct = {0};
/* USER CODE BEGIN MX_GPIO_Init_1 */
/* USER CODE END MX_GPIO_Init_1 */

  /* GPIO Ports Clock Enable */
  __HAL_RCC_GPIOH_CLK_ENABLE();
  __HAL_RCC_GPIOA_CLK_ENABLE();
  __HAL_RCC_GPIOC_CLK_ENABLE();
  __HAL_RCC_GPIOD_CLK_ENABLE();
  __HAL_RCC_GPIOB_CLK_ENABLE();

  /*Configure GPIO pin Output Level */
  HAL_GPIO_WritePin(GPIOD, LD4_GREEN_Pin|LD3_ORANGE_Pin|LD5_RED_Pin|LD6_BLUE_Pin
                          |AUDIO_RST_Pin, GPIO_PIN_RESET);

  /*Configure GPIO pins : LD4_GREEN_Pin LD3_ORANGE_Pin LD5_RED_Pin LD6_BLUE_Pin
                           AUDIO_RST_Pin */
  GPIO_InitStruct.Pin = LD4_GREEN_Pin|LD3_ORANGE_Pin|LD5_RED_Pin|LD6_BLUE_Pin
                          |AUDIO_RST_Pin;
  GPIO_InitStruct.Mode = GPIO_MODE_OUTPUT_PP;
  GPIO_InitStruct.Pull = GPIO_NOPULL;
  GPIO_InitStruct.Speed = GPIO_SPEED_FREQ_LOW;
  HAL_GPIO_Init(GPIOD, &GPIO_InitStruct);

/* USER CODE BEGIN MX_GPIO_Init_2 */
/* USER CODE END MX_GPIO_Init_2 */
}

/* USER CODE BEGIN 4 */

/* USER CODE END 4 */

/**
  * @brief  This function is executed in case of error occurrence.
  * @retval None
  */
void Error_Handler(void)
{
  /* USER CODE BEGIN Error_Handler_Debug */
  /* помилка: CS43L22 не відповідає по I2C або не стартували такти. Блимає червоний */
  __disable_irq();
  GPIOD->BSRR = (uint32_t)(LD4_GREEN_Pin | LD3_ORANGE_Pin | LD6_BLUE_Pin) << 16;
  while (1)
  {
    GPIOD->ODR ^= LD5_RED_Pin;
    for (volatile uint32_t i = 0; i < 2000000U; i++)
    {
    }
  }
  /* USER CODE END Error_Handler_Debug */
}

#ifdef  USE_FULL_ASSERT
void assert_failed(uint8_t *file, uint32_t line)
{
  /* USER CODE BEGIN 6 */
  (void)file; (void)line;
  /* USER CODE END 6 */
}
#endif /* USE_FULL_ASSERT */
