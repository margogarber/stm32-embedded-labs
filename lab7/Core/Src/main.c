/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : main.c
  * @brief          : Lab7 - Communication interfaces (SPI).
  *                   Плата читає акселерометр LIS302DL по SPI1 і світлодіодами
  *                   показує, в який бік її нахилено.
  ******************************************************************************
  * Плата: STM32F407G-DISC1 (STM32F407VG), HAL.
  * SPI1: PA5 SCK, PA6 MISO, PA7 MOSI, режим 3 (CPOL = 1, CPHA = 1),
  * 84 МГц / 16 = 5,25 МГц. CS акселерометра: PE3, активний нуль.
  * Нахил: вперед - червоний (PD14), назад - синій (PD15),
  *        вліво - зелений (PD12), вправо - оранжевий (PD13).
  * Напрямки рахуються від осей акселерометра:
  *   вперед - вісь +Y опускається (Y < 0), назад - піднімається (Y > 0),
  *   вправо - вісь +X опускається (X < 0), вліво - піднімається (X > 0).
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
typedef enum
{
  CHIP_NONE = 0,
  CHIP_LIS302DL,   /* старі плати MB997B */
  CHIP_LIS3DSH     /* нові плати MB997C, на випадок якщо стенд саме такий */
} chip_t;
/* USER CODE END PTD */

/* Private define ------------------------------------------------------------*/
/* USER CODE BEGIN PD */
#define SPI_TIMEOUT_MS      5U

/* перший байт кадру: біт 7 - читання, біт 6 - автоінкремент адреси (тільки LIS302DL) */
#define LIS_READ            0x80U
#define LIS_MS              0x40U

/* регістри LIS302DL */
#define REG_WHO_AM_I        0x0FU   /* LIS302DL відповідає 0x3B, LIS3DSH 0x3F */
#define REG_CTRL1           0x20U   /* у LIS3DSH на цій адресі CTRL_REG4 */
#define REG_CTRL2           0x21U
#define REG_CTRL3           0x22U
#define REG_OUT_X           0x29U   /* далі через один: 0x2B Y, 0x2D Z */
#define LIS3DSH_CTRL5       0x24U
#define LIS3DSH_CTRL6       0x25U

#define ID_LIS302DL         0x3BU
#define ID_LIS3DSH          0x3FU

/* LIS302DL CTRL_REG1: DR = 0 (100 Гц), PD = 1 (увімкнено), FS = 0 (+-2,3 g), Z, Y, X увімкнені */
#define LIS302DL_CTRL1_VAL  0x47U
/* LIS3DSH CTRL_REG4: ODR = 0110 (100 Гц), Z, Y, X увімкнені; CTRL_REG6: ADD_INC = 1 */
#define LIS3DSH_CTRL4_VAL   0x67U
#define LIS3DSH_CTRL6_VAL   0x10U

#define POLL_MS             20U     /* читаємо 50 разів на секунду */
#define AVG_N               4U      /* ковзне середнє за 80 мс */
#define TILT_ON_MG          300     /* sin(17,5 град) ~ 0,30 g: вмикаємо світлодіод */
#define TILT_OFF_MG         200     /* sin(11,5 град) ~ 0,20 g: вимикаємо (гістерезис) */

#define TILT_FWD            0x01U
#define TILT_BACK           0x02U
#define TILT_LEFT           0x04U
#define TILT_RIGHT          0x08U
/* USER CODE END PD */

/* Private macro -------------------------------------------------------------*/
/* USER CODE BEGIN PM */
#define ALL_LEDS (LD4_GREEN_Pin | LD3_ORANGE_Pin | LD5_RED_Pin | LD6_BLUE_Pin)
/* USER CODE END PM */

/* Private variables ---------------------------------------------------------*/
SPI_HandleTypeDef hspi1;

/* USER CODE BEGIN PV */
/* стан для Live Expressions у CubeIDE і для скрипта Renode */
volatile uint8_t  who_am_i;        /* прочитаний регістр 0x0F */
volatile uint32_t chip_type;       /* chip_t */
volatile uint8_t  ctrl1_readback;  /* CTRL_REG1 після запису */
volatile uint32_t spi_frames;      /* скільки кадрів CS low ... CS high пройшло */
volatile uint32_t spi_errors;      /* відповіді HAL, відмінні від HAL_OK */
volatile uint32_t samples;         /* скільки разів прочитали X, Y, Z */
volatile int8_t   raw_x, raw_y, raw_z;   /* останні сирі значення */
volatile int16_t  ax_mg, ay_mg, az_mg;   /* після усереднення, у міліg */
volatile uint8_t  tilt;            /* маска TILT_* */

static int8_t  hist[3][AVG_N];
static uint8_t hist_pos;
static uint8_t hist_fill;
static uint16_t mg_per_lsb_x100;   /* 1800 для LIS302DL, 1536 для LIS3DSH (старший байт) */
/* USER CODE END PV */

/* Private function prototypes -----------------------------------------------*/
void SystemClock_Config(void);
static void MX_GPIO_Init(void);
static void MX_SPI1_Init(void);
/* USER CODE BEGIN PFP */
static HAL_StatusTypeDef lis_frame(const uint8_t *tx, uint8_t *rx, uint16_t n);
static uint8_t lis_read_reg(uint8_t reg);
static void lis_write_reg(uint8_t reg, uint8_t val);
static void lis_init(void);
static void lis_read_xyz(void);
static uint8_t tilt_update(uint8_t old);
static void leds_show(uint8_t mask);
/* USER CODE END PFP */

/* Private user code ---------------------------------------------------------*/
/* USER CODE BEGIN 0 */

/* Один кадр SPI: CS у нуль, n байт в обидва боки, CS в одиницю */
static HAL_StatusTypeDef lis_frame(const uint8_t *tx, uint8_t *rx, uint16_t n)
{
  HAL_StatusTypeDef st;

  HAL_GPIO_WritePin(MEMS_CS_GPIO_Port, MEMS_CS_Pin, GPIO_PIN_RESET);
  st = HAL_SPI_TransmitReceive(&hspi1, (uint8_t *)tx, rx, n, SPI_TIMEOUT_MS);
  HAL_GPIO_WritePin(MEMS_CS_GPIO_Port, MEMS_CS_Pin, GPIO_PIN_SET);

  spi_frames++;
  if (st != HAL_OK)
  {
    spi_errors++;
  }
  return st;
}

/* Читання: 1 байт команди (0x80 | адреса), другий байт - відповідь датчика */
static uint8_t lis_read_reg(uint8_t reg)
{
  uint8_t tx[2] = {(uint8_t)(LIS_READ | reg), 0x00};
  uint8_t rx[2] = {0, 0};

  lis_frame(tx, rx, 2);
  return rx[1];
}

/* Запис: адреса з нулем у біті 7, потім значення */
static void lis_write_reg(uint8_t reg, uint8_t val)
{
  uint8_t tx[2] = {reg, val};
  uint8_t rx[2];

  lis_frame(tx, rx, 2);
}

static void lis_init(void)
{
  HAL_Delay(10);   /* після живлення датчик 3 мс вантажить калібровку з пам'яті */

  who_am_i = lis_read_reg(REG_WHO_AM_I);
  if (who_am_i == ID_LIS302DL)
  {
    chip_type = CHIP_LIS302DL;
    mg_per_lsb_x100 = 1800;              /* 18 мг на одиницю при +-2,3 g */
    lis_write_reg(REG_CTRL2, 0x00);      /* фільтр верхніх частот вимкнений */
    lis_write_reg(REG_CTRL3, 0x00);      /* виводи INT1/INT2 не використовуємо */
    lis_write_reg(REG_CTRL1, LIS302DL_CTRL1_VAL);
  }
  else if (who_am_i == ID_LIS3DSH)
  {
    chip_type = CHIP_LIS3DSH;
    mg_per_lsb_x100 = 1536;              /* 0,06 мг * 256: беремо тільки старший байт */
    lis_write_reg(LIS3DSH_CTRL5, 0x00);  /* +-2 g */
    lis_write_reg(LIS3DSH_CTRL6, LIS3DSH_CTRL6_VAL);
    lis_write_reg(REG_CTRL1, LIS3DSH_CTRL4_VAL);
  }
  else
  {
    Error_Handler();   /* датчик не відповів (0x00 або 0xFF) або це щось інше */
  }

  ctrl1_readback = lis_read_reg(REG_CTRL1);
  if (ctrl1_readback != (chip_type == CHIP_LIS302DL ? LIS302DL_CTRL1_VAL : LIS3DSH_CTRL4_VAL))
  {
    Error_Handler();
  }
  HAL_Delay(10);       /* перше вимірювання готове через 1/ODR = 10 мс */
}

/* X, Y, Z одним кадром з 6 байтів: команда і 5 байтів даних.
   Адреси 0x29..0x2D: X, (0x2A), Y, (0x2C), Z. У LIS3DSH на тих самих адресах
   старші байти OUT_X_H, OUT_Y_H, OUT_Z_H, а між ними молодші байти. */
static void lis_read_xyz(void)
{
  uint8_t tx[6] = {0};
  uint8_t rx[6] = {0};
  int32_t sum[3] = {0, 0, 0};

  tx[0] = (uint8_t)(LIS_READ | REG_OUT_X | (chip_type == CHIP_LIS302DL ? LIS_MS : 0U));
  if (lis_frame(tx, rx, 6) != HAL_OK)
  {
    return;
  }

  raw_x = (int8_t)rx[1];
  raw_y = (int8_t)rx[3];
  raw_z = (int8_t)rx[5];
  samples++;

  hist[0][hist_pos] = raw_x;
  hist[1][hist_pos] = raw_y;
  hist[2][hist_pos] = raw_z;
  hist_pos = (uint8_t)((hist_pos + 1U) % AVG_N);
  if (hist_fill < AVG_N)
  {
    hist_fill++;
  }

  for (uint8_t a = 0; a < 3; a++)
  {
    for (uint8_t i = 0; i < hist_fill; i++)
    {
      sum[a] += hist[a][i];
    }
    sum[a] = sum[a] * (int32_t)mg_per_lsb_x100 / (int32_t)(100 * hist_fill);
  }
  ax_mg = (int16_t)sum[0];
  ay_mg = (int16_t)sum[1];
  az_mg = (int16_t)sum[2];
}

/* Для кожного напрямку свій поріг: вмикається при 300 мг, гасне нижче 200 мг */
static uint8_t tilt_dir(uint8_t old, uint8_t bit, int16_t v)
{
  if (v > TILT_ON_MG)
  {
    return bit;
  }
  if ((old & bit) && v > TILT_OFF_MG)
  {
    return bit;
  }
  return 0;
}

static uint8_t tilt_update(uint8_t old)
{
  uint8_t m = 0;

  m |= tilt_dir(old, TILT_FWD,   (int16_t)-ay_mg);
  m |= tilt_dir(old, TILT_BACK,  ay_mg);
  m |= tilt_dir(old, TILT_LEFT,  ax_mg);
  m |= tilt_dir(old, TILT_RIGHT, (int16_t)-ax_mg);
  return m;
}

/* Одним записом у BSRR: потрібні світлодіоди вмикаємо, решту гасимо */
static void leds_show(uint8_t mask)
{
  uint32_t on = 0;

  if (mask & TILT_FWD)   { on |= LD5_RED_Pin; }
  if (mask & TILT_BACK)  { on |= LD6_BLUE_Pin; }
  if (mask & TILT_LEFT)  { on |= LD4_GREEN_Pin; }
  if (mask & TILT_RIGHT) { on |= LD3_ORANGE_Pin; }
  GPIOD->BSRR = on | ((uint32_t)(ALL_LEDS & ~on) << 16);
}
/* USER CODE END 0 */

/**
  * @brief  The application entry point.
  * @retval int
  */
int main(void)
{

  /* USER CODE BEGIN 1 */
  uint32_t last_poll;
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
  MX_SPI1_Init();
  /* USER CODE BEGIN 2 */
  lis_init();
  last_poll = HAL_GetTick();
  /* USER CODE END 2 */

  /* Infinite loop */
  /* USER CODE BEGIN WHILE */
  while (1)
  {
    /* USER CODE END WHILE */

    /* USER CODE BEGIN 3 */
    if (HAL_GetTick() - last_poll >= POLL_MS)
    {
      last_poll += POLL_MS;
      lis_read_xyz();
      tilt = tilt_update(tilt);
      leds_show(tilt);
    }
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
}

/**
  * @brief SPI1 Initialization Function
  * @param None
  * @retval None
  */
static void MX_SPI1_Init(void)
{

  /* USER CODE BEGIN SPI1_Init 0 */
  /* SPI1 на APB2 = 84 МГц. LIS302DL витримує до 10 МГц, тому дільник 16: 5,25 МГц.
     Режим 3: у спокої SCK = 1, дані читаються на передньому (висхідному) фронті */
  /* USER CODE END SPI1_Init 0 */

  /* USER CODE BEGIN SPI1_Init 1 */

  /* USER CODE END SPI1_Init 1 */
  /* SPI1 parameter configuration*/
  hspi1.Instance = SPI1;
  hspi1.Init.Mode = SPI_MODE_MASTER;
  hspi1.Init.Direction = SPI_DIRECTION_2LINES;
  hspi1.Init.DataSize = SPI_DATASIZE_8BIT;
  hspi1.Init.CLKPolarity = SPI_POLARITY_HIGH;
  hspi1.Init.CLKPhase = SPI_PHASE_2EDGE;
  hspi1.Init.NSS = SPI_NSS_SOFT;
  hspi1.Init.BaudRatePrescaler = SPI_BAUDRATEPRESCALER_16;
  hspi1.Init.FirstBit = SPI_FIRSTBIT_MSB;
  hspi1.Init.TIMode = SPI_TIMODE_DISABLE;
  hspi1.Init.CRCCalculation = SPI_CRCCALCULATION_DISABLE;
  hspi1.Init.CRCPolynomial = 10;
  if (HAL_SPI_Init(&hspi1) != HAL_OK)
  {
    Error_Handler();
  }
  /* USER CODE BEGIN SPI1_Init 2 */

  /* USER CODE END SPI1_Init 2 */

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
  __HAL_RCC_GPIOE_CLK_ENABLE();
  __HAL_RCC_GPIOH_CLK_ENABLE();
  __HAL_RCC_GPIOA_CLK_ENABLE();
  __HAL_RCC_GPIOD_CLK_ENABLE();

  /*Configure GPIO pin Output Level */
  HAL_GPIO_WritePin(MEMS_CS_GPIO_Port, MEMS_CS_Pin, GPIO_PIN_SET);

  /*Configure GPIO pin Output Level */
  HAL_GPIO_WritePin(GPIOD, LD4_GREEN_Pin|LD3_ORANGE_Pin|LD5_RED_Pin|LD6_BLUE_Pin, GPIO_PIN_RESET);

  /*Configure GPIO pin : MEMS_CS_Pin */
  GPIO_InitStruct.Pin = MEMS_CS_Pin;
  GPIO_InitStruct.Mode = GPIO_MODE_OUTPUT_PP;
  GPIO_InitStruct.Pull = GPIO_NOPULL;
  GPIO_InitStruct.Speed = GPIO_SPEED_FREQ_HIGH;
  HAL_GPIO_Init(MEMS_CS_GPIO_Port, &GPIO_InitStruct);

  /*Configure GPIO pins : LD4_GREEN_Pin LD3_ORANGE_Pin LD5_RED_Pin LD6_BLUE_Pin */
  GPIO_InitStruct.Pin = LD4_GREEN_Pin|LD3_ORANGE_Pin|LD5_RED_Pin|LD6_BLUE_Pin;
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
  /* помилка: акселерометр не відповів по SPI. Блимають усі чотири світлодіоди разом */
  __disable_irq();
  while (1)
  {
    GPIOD->ODR ^= ALL_LEDS;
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
