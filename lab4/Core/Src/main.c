/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : main.c
  * @brief          : Lab4 - Analog to Digital Converter.
  *                   ADC1 вимірює напругу на потенціометрах PA1, PA2, PA3,
  *                   TIM4 у режимі PWM задає яскравість світлодіодів.
  ******************************************************************************
  * Плата: STM32F407G-DISC1 (STM32F407VG), HAL.
  * PA1 ADC1_IN1 потенціометр 1 -> TIM4_CH1 PD12 LD4 зелений
  * PA2 ADC1_IN2 потенціометр 2 -> TIM4_CH2 PD13 LD3 оранжевий
  * PA3 ADC1_IN3 потенціометр 3 -> TIM4_CH3 PD14 LD5 червоний
  * PD15 LD6 синій (GPIO) горить, поки йде серія вимірювань.
  * На віддаленому стенді кафедри підключений тільки потенціометр на PA1.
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

/* USER CODE END PTD */

/* Private define ------------------------------------------------------------*/
/* USER CODE BEGIN PD */
#define POT_COUNT        3U      /* кількість потенціометрів */
#define ADC_SAMPLES      128U    /* вимірювань на одне усереднення (> 100) */
#define ADC_MAX_CODE     4095U   /* 12 біт */
#define MEAS_PERIOD_MS   20U     /* період оновлення яскравості, 50 разів за секунду */
#define PWM_TOP          1000U   /* ARR + 1 у TIM4: 1000 кроків яскравості */

/* Калібрувальне значення VREFINT, записане ST на заводі при VDDA = 3,3 В
   (RM0090, розділ 13.10; datasheet STM32F407, табл. "Internal reference voltage calibration values") */
#define VREFINT_CAL_PTR ((const uint16_t *)0x1FFF7A2AUL)
#define VREFINT_CAL_MV   3300U
/* USER CODE END PD */

/* Private macro -------------------------------------------------------------*/
/* USER CODE BEGIN PM */

/* USER CODE END PM */

/* Private variables ---------------------------------------------------------*/
ADC_HandleTypeDef hadc1;

TIM_HandleTypeDef htim4;

/* USER CODE BEGIN PV */
/* Результати для Live Expressions у CubeIDE і для скрипта Renode */
volatile uint16_t pot_raw_avg[POT_COUNT];  /* середній код ADC за 128 вимірювань */
volatile uint16_t pot_raw_min[POT_COUNT];  /* найменший код у серії */
volatile uint16_t pot_raw_max[POT_COUNT];  /* найбільший код у серії */
volatile uint32_t pot_mv[POT_COUNT];       /* напруга, мВ */
volatile float    pot_volts[POT_COUNT];    /* напруга, В */
volatile uint16_t led_ccr[POT_COUNT];      /* записане в CCR1..CCR3, 0..1000 */
volatile uint16_t vref_raw_avg;            /* середній код каналу VREFINT */
volatile uint32_t vdda_mv;                 /* опорна напруга ADC, обчислена через VREFINT */
volatile uint32_t meas_cycles;             /* скільки серій виміряно від старту */

static const uint32_t pot_channel[POT_COUNT] = {ADC_CHANNEL_1, ADC_CHANNEL_2, ADC_CHANNEL_3};
static const uint32_t pot_tim_ch[POT_COUNT]  = {TIM_CHANNEL_1, TIM_CHANNEL_2, TIM_CHANNEL_3};
/* USER CODE END PV */

/* Private function prototypes -----------------------------------------------*/
void SystemClock_Config(void);
static void MX_GPIO_Init(void);
static void MX_ADC1_Init(void);
static void MX_TIM4_Init(void);
/* USER CODE BEGIN PFP */
static uint32_t adc_sum(uint32_t channel, uint16_t *min, uint16_t *max);
static void measure_all(void);
/* USER CODE END PFP */

/* Private user code ---------------------------------------------------------*/
/* USER CODE BEGIN 0 */

/* ADC_SAMPLES перетворень одного каналу в режимі опитування.
   Повертає суму кодів, у min і max записує крайні значення. */
static uint32_t adc_sum(uint32_t channel, uint16_t *min, uint16_t *max)
{
  ADC_ChannelConfTypeDef cfg = {0};
  uint32_t sum = 0;
  uint16_t lo = 0xFFFF, hi = 0;

  /* канал ставимо першим (і єдиним) у регулярну послідовність: SQR3 */
  cfg.Channel = channel;
  cfg.Rank = 1;
  cfg.SamplingTime = ADC_SAMPLETIME_480CYCLES;
  if (HAL_ADC_ConfigChannel(&hadc1, &cfg) != HAL_OK)
  {
    Error_Handler();
  }

  for (uint32_t i = 0; i < ADC_SAMPLES; i++)
  {
    HAL_ADC_Start(&hadc1);                           /* CR2.SWSTART = 1 */
    if (HAL_ADC_PollForConversion(&hadc1, 2) != HAL_OK)  /* чекаємо SR.EOC */
    {
      Error_Handler();
    }
    uint16_t v = (uint16_t)HAL_ADC_GetValue(&hadc1); /* читання DR скидає EOC */
    sum += v;
    if (v < lo) lo = v;
    if (v > hi) hi = v;
  }
  *min = lo;
  *max = hi;
  return sum;
}

/* Одна серія: VREFINT, потім три потенціометри, потім оновлення ШІМ */
static void measure_all(void)
{
  uint16_t lo, hi;
  uint32_t sum;
  uint16_t cal = *VREFINT_CAL_PTR;

  HAL_GPIO_WritePin(LD6_BLUE_GPIO_Port, LD6_BLUE_Pin, GPIO_PIN_SET);

  /* VDDA = 3,3 В * VREFINT_CAL / VREFINT_виміряне.
     На Discovery живлення 3,0 В, а не 3,3 В, тому опору міряємо, а не беремо з голови. */
  sum = adc_sum(ADC_CHANNEL_VREFINT, &lo, &hi);
  vref_raw_avg = (uint16_t)((sum + ADC_SAMPLES / 2) / ADC_SAMPLES);
  if (cal > 1000U && cal < 2000U && sum > 0U)
  {
    vdda_mv = (uint32_t)(((uint64_t)VREFINT_CAL_MV * cal * ADC_SAMPLES + sum / 2) / sum);
  }
  else
  {
    vdda_mv = 3000U;  /* калібрування не прочиталося: номінал плати */
  }

  for (uint32_t n = 0; n < POT_COUNT; n++)
  {
    sum = adc_sum(pot_channel[n], &lo, &hi);
    pot_raw_min[n] = lo;
    pot_raw_max[n] = hi;
    pot_raw_avg[n] = (uint16_t)((sum + ADC_SAMPLES / 2) / ADC_SAMPLES);

    /* U = код / 4095 * VDDA, рахуємо від суми, щоб не втратити дробову частину середнього */
    pot_mv[n] = (uint32_t)(((uint64_t)sum * vdda_mv + (ADC_MAX_CODE * ADC_SAMPLES) / 2)
                           / (ADC_MAX_CODE * ADC_SAMPLES));
    pot_volts[n] = (float)sum * (float)vdda_mv / (1000.0f * ADC_MAX_CODE * ADC_SAMPLES);

    /* яскравість: код 0 -> 0 %, код 4095 (повний поворот) -> 100 % */
    led_ccr[n] = (uint16_t)(((uint64_t)sum * PWM_TOP + (ADC_MAX_CODE * ADC_SAMPLES) / 2)
                            / (ADC_MAX_CODE * ADC_SAMPLES));
    __HAL_TIM_SET_COMPARE(&htim4, pot_tim_ch[n], led_ccr[n]);
  }

  meas_cycles++;
  HAL_GPIO_WritePin(LD6_BLUE_GPIO_Port, LD6_BLUE_Pin, GPIO_PIN_RESET);
}
/* USER CODE END 0 */

/**
  * @brief  The application entry point.
  * @retval int
  */
int main(void)
{

  /* USER CODE BEGIN 1 */
  uint32_t last_ms;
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
  MX_ADC1_Init();
  MX_TIM4_Init();
  /* USER CODE BEGIN 2 */
  /* три канали ШІМ стартують з CCR = 0, світлодіоди погашені до першого вимірювання */
  if (HAL_TIM_PWM_Start(&htim4, TIM_CHANNEL_1) != HAL_OK ||
      HAL_TIM_PWM_Start(&htim4, TIM_CHANNEL_2) != HAL_OK ||
      HAL_TIM_PWM_Start(&htim4, TIM_CHANNEL_3) != HAL_OK)
  {
    Error_Handler();
  }
  last_ms = HAL_GetTick();
  measure_all();
  /* USER CODE END 2 */

  /* Infinite loop */
  /* USER CODE BEGIN WHILE */
  while (1)
  {
    /* USER CODE END WHILE */

    /* USER CODE BEGIN 3 */
    /* нова серія кожні 20 мс за SysTick */
    if (HAL_GetTick() - last_ms >= MEAS_PERIOD_MS)
    {
      last_ms += MEAS_PERIOD_MS;
      measure_all();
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
  * @brief ADC1 Initialization Function
  * @param None
  * @retval None
  */
static void MX_ADC1_Init(void)
{

  /* USER CODE BEGIN ADC1_Init 0 */
  /* ADCCLK = PCLK2 / 4 = 84 / 4 = 21 МГц (максимум для F407 - 36 МГц).
     Одне перетворення: (480 + 12) / 21 МГц = 23,4 мкс */
  /* USER CODE END ADC1_Init 0 */

  ADC_ChannelConfTypeDef sConfig = {0};

  /* USER CODE BEGIN ADC1_Init 1 */

  /* USER CODE END ADC1_Init 1 */

  /** Configure the global features of the ADC (Clock, Resolution, Data Alignment and number of conversion)
  */
  hadc1.Instance = ADC1;
  hadc1.Init.ClockPrescaler = ADC_CLOCK_SYNC_PCLK_DIV4;
  hadc1.Init.Resolution = ADC_RESOLUTION_12B;
  hadc1.Init.ScanConvMode = DISABLE;
  hadc1.Init.ContinuousConvMode = DISABLE;
  hadc1.Init.DiscontinuousConvMode = DISABLE;
  hadc1.Init.ExternalTrigConvEdge = ADC_EXTERNALTRIGCONVEDGE_NONE;
  hadc1.Init.ExternalTrigConv = ADC_SOFTWARE_START;
  hadc1.Init.DataAlign = ADC_DATAALIGN_RIGHT;
  hadc1.Init.NbrOfConversion = 1;
  hadc1.Init.DMAContinuousRequests = DISABLE;
  hadc1.Init.EOCSelection = ADC_EOC_SINGLE_CONV;
  if (HAL_ADC_Init(&hadc1) != HAL_OK)
  {
    Error_Handler();
  }

  /** Configure for the selected ADC regular channel its corresponding rank in the sequencer and its sample time.
  */
  sConfig.Channel = ADC_CHANNEL_1;
  sConfig.Rank = 1;
  sConfig.SamplingTime = ADC_SAMPLETIME_480CYCLES;
  if (HAL_ADC_ConfigChannel(&hadc1, &sConfig) != HAL_OK)
  {
    Error_Handler();
  }
  /* USER CODE BEGIN ADC1_Init 2 */
  /* решту каналів (IN2, IN3, VREFINT) перемикає adc_sum() перед кожною серією */
  /* USER CODE END ADC1_Init 2 */

}

/**
  * @brief TIM4 Initialization Function
  * @param None
  * @retval None
  */
static void MX_TIM4_Init(void)
{

  /* USER CODE BEGIN TIM4_Init 0 */
  /* TIM4CLK = 84 МГц (APB1 42 МГц, дільник 4 -> таймери x2).
     PSC = 83 -> 1 МГц, ARR = 999 -> ШІМ 1 кГц, CCR 0..1000 = 0..100 % */
  /* USER CODE END TIM4_Init 0 */

  TIM_ClockConfigTypeDef sClockSourceConfig = {0};
  TIM_MasterConfigTypeDef sMasterConfig = {0};
  TIM_OC_InitTypeDef sConfigOC = {0};

  /* USER CODE BEGIN TIM4_Init 1 */

  /* USER CODE END TIM4_Init 1 */
  htim4.Instance = TIM4;
  htim4.Init.Prescaler = 83;
  htim4.Init.CounterMode = TIM_COUNTERMODE_UP;
  htim4.Init.Period = 999;
  htim4.Init.ClockDivision = TIM_CLOCKDIVISION_DIV1;
  htim4.Init.AutoReloadPreload = TIM_AUTORELOAD_PRELOAD_ENABLE;
  if (HAL_TIM_Base_Init(&htim4) != HAL_OK)
  {
    Error_Handler();
  }
  sClockSourceConfig.ClockSource = TIM_CLOCKSOURCE_INTERNAL;
  if (HAL_TIM_ConfigClockSource(&htim4, &sClockSourceConfig) != HAL_OK)
  {
    Error_Handler();
  }
  if (HAL_TIM_PWM_Init(&htim4) != HAL_OK)
  {
    Error_Handler();
  }
  sMasterConfig.MasterOutputTrigger = TIM_TRGO_RESET;
  sMasterConfig.MasterSlaveMode = TIM_MASTERSLAVEMODE_DISABLE;
  if (HAL_TIMEx_MasterConfigSynchronization(&htim4, &sMasterConfig) != HAL_OK)
  {
    Error_Handler();
  }
  sConfigOC.OCMode = TIM_OCMODE_PWM1;
  sConfigOC.Pulse = 0;
  sConfigOC.OCPolarity = TIM_OCPOLARITY_HIGH;
  sConfigOC.OCFastMode = TIM_OCFAST_DISABLE;
  if (HAL_TIM_PWM_ConfigChannel(&htim4, &sConfigOC, TIM_CHANNEL_1) != HAL_OK)
  {
    Error_Handler();
  }
  if (HAL_TIM_PWM_ConfigChannel(&htim4, &sConfigOC, TIM_CHANNEL_2) != HAL_OK)
  {
    Error_Handler();
  }
  if (HAL_TIM_PWM_ConfigChannel(&htim4, &sConfigOC, TIM_CHANNEL_3) != HAL_OK)
  {
    Error_Handler();
  }
  /* USER CODE BEGIN TIM4_Init 2 */
  /* CCR буферизований (OCxPE = 1): нове значення спрацює з наступного періоду */
  /* USER CODE END TIM4_Init 2 */
  HAL_TIM_MspPostInit(&htim4);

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
  __HAL_RCC_GPIOD_CLK_ENABLE();

  /*Configure GPIO pin Output Level */
  HAL_GPIO_WritePin(LD6_BLUE_GPIO_Port, LD6_BLUE_Pin, GPIO_PIN_RESET);

  /*Configure GPIO pin : LD6_BLUE_Pin */
  GPIO_InitStruct.Pin = LD6_BLUE_Pin;
  GPIO_InitStruct.Mode = GPIO_MODE_OUTPUT_PP;
  GPIO_InitStruct.Pull = GPIO_NOPULL;
  GPIO_InitStruct.Speed = GPIO_SPEED_FREQ_LOW;
  HAL_GPIO_Init(LD6_BLUE_GPIO_Port, &GPIO_InitStruct);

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
  /* помилка: гасимо ШІМ, синій світлодіод горить постійно */
  __disable_irq();
  TIM4->CR1 &= ~TIM_CR1_CEN;
  GPIOD->BSRR = LD6_BLUE_Pin;
  while (1)
  {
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
