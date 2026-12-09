/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : main.c
  * @brief          : Lab2 - LEDs, Buttons, Interrupts.
  *                   4 алгоритми гірлянди на PD12..PD15, перемикання кнопкою PA0
  *                   (переривання EXTI0) або автоматично кожні 3 с
  ******************************************************************************
  * Плата: STM32F407G-DISC1 (STM32F407VG), HAL.
  * LD4 зелений PD12, LD3 оранжевий PD13, LD5 червоний PD14, LD6 синій PD15.
  * B1 (синя кнопка USER) - PA0, при натисканні на піні 1.
  ******************************************************************************
  */
/* USER CODE END Header */
/* Includes ------------------------------------------------------------------*/
#include "main.h"

/* Private includes ----------------------------------------------------------*/
/* USER CODE BEGIN Includes */
#include <stdint.h>
/* USER CODE END Includes */

/* Private typedef -----------------------------------------------------------*/
/* USER CODE BEGIN PTD */
/* Алгоритм блимання: таблиця кадрів і тривалість одного кадру */
typedef struct
{
  const uint8_t *frames;   /* маска LED: біт0 зелений, біт1 оранжевий, біт2 червоний, біт3 синій */
  uint8_t        count;    /* кількість кадрів */
  uint16_t       step_ms;  /* скільки тримати один кадр */
} LedPattern;
/* USER CODE END PTD */

/* Private define ------------------------------------------------------------*/
/* USER CODE BEGIN PD */
/* 1 - алгоритм змінюється сам кожні 3 с (віддалений стенд, кнопку там не натиснути).
   0 - тільки кнопкою. Можна задати при збірці: make AUTO_SWITCH=0 */
#ifndef AUTO_SWITCH
#define AUTO_SWITCH     1
#endif
#define AUTO_SWITCH_MS  3000u

/* друге спрацювання кнопки раніше ніж за 200 мс вважаємо брязкотом */
#define DEBOUNCE_MS     200u

#define LED_G  (1u << 0)
#define LED_O  (1u << 1)
#define LED_R  (1u << 2)
#define LED_B  (1u << 3)
#define LED_ALL (LED_G | LED_O | LED_R | LED_B)

/* PD12..PD15 ідуть підряд, тому маска зсувається на 12 */
#define LED_SHIFT 12u
#define LED_PINS  (LD4_GREEN_Pin | LD3_ORANGE_Pin | LD5_RED_Pin | LD6_BLUE_Pin)
/* USER CODE END PD */

/* Private macro -------------------------------------------------------------*/
/* USER CODE BEGIN PM */
#define COUNT_OF(a) (sizeof(a) / sizeof((a)[0]))
/* USER CODE END PM */

/* Private variables ---------------------------------------------------------*/

/* USER CODE BEGIN PV */
/* 0: вогник біжить по колу за годинниковою стрілкою */
static const uint8_t pat_run[] = { LED_G, LED_O, LED_R, LED_B };

/* 1: коло заповнюється по одному, потім гасне з того ж боку */
static const uint8_t pat_fill[] =
{
  0, LED_G, LED_G | LED_O, LED_G | LED_O | LED_R, LED_ALL,
  LED_O | LED_R | LED_B, LED_R | LED_B, LED_B
};

/* 2: двійковий лічильник 0..15, зелений - молодший розряд */
static const uint8_t pat_count[] =
{
  0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15
};

/* 3: пари навхрест, зелений+червоний і оранжевий+синій по черзі */
static const uint8_t pat_cross[] = { LED_G | LED_R, LED_O | LED_B };

static const LedPattern patterns[] =
{
  { pat_run,   COUNT_OF(pat_run),   150 },
  { pat_fill,  COUNT_OF(pat_fill),  120 },
  { pat_count, COUNT_OF(pat_count), 180 },
  { pat_cross, COUNT_OF(pat_cross), 250 },
};

/* змінні спільні з перериванням, тому volatile */
static volatile uint8_t  btn_event   = 0;  /* 1 - було натискання, головний цикл ще не обробив */
static volatile uint32_t btn_last_ms = 0;  /* час останнього прийнятого натискання */
/* USER CODE END PV */

/* Private function prototypes -----------------------------------------------*/
void SystemClock_Config(void);
static void MX_GPIO_Init(void);
/* USER CODE BEGIN PFP */
static void Leds_Show(uint8_t mask);
/* USER CODE END PFP */

/* Private user code ---------------------------------------------------------*/
/* USER CODE BEGIN 0 */
/* Стан усіх чотирьох LED одним записом у BSRR:
   молодші 16 біт вмикають піни, старші вимикають */
static void Leds_Show(uint8_t mask)
{
  uint32_t on  = ((uint32_t)(mask & LED_ALL)) << LED_SHIFT;
  uint32_t off = LED_PINS & ~on;
  GPIOD->BSRR = on | (off << 16);
}

/* Викликається з HAL_GPIO_EXTI_IRQHandler() у EXTI0_IRQHandler.
   Тут тільки ставимо прапорець, решта роботи в головному циклі */
void HAL_GPIO_EXTI_Callback(uint16_t GPIO_Pin)
{
  if (GPIO_Pin == B1_Pin)
  {
    uint32_t now = HAL_GetTick();
    if (now - btn_last_ms >= DEBOUNCE_MS)
    {
      btn_last_ms = now;
      btn_event = 1;
    }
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
  /* USER CODE BEGIN 2 */
  uint8_t  mode       = 0;               /* номер поточного алгоритму */
  uint8_t  frame      = 0;               /* номер кадру в алгоритмі */
  uint32_t frame_tick = HAL_GetTick();   /* коли показали поточний кадр */
  uint32_t mode_tick  = frame_tick;      /* коли ввімкнули поточний алгоритм */

  Leds_Show(patterns[mode].frames[0]);
  /* USER CODE END 2 */

  /* Infinite loop */
  /* USER CODE BEGIN WHILE */
  while (1)
  {
    /* USER CODE END WHILE */

    /* USER CODE BEGIN 3 */
    uint32_t now = HAL_GetTick();
    uint8_t  switch_mode = 0;

    if (btn_event)
    {
      btn_event = 0;
      switch_mode = 1;
    }
#if AUTO_SWITCH
    if (now - mode_tick >= AUTO_SWITCH_MS)
    {
      switch_mode = 1;
    }
#endif

    if (switch_mode)
    {
      /* наступний алгоритм, після останнього знову перший */
      mode = (uint8_t)((mode + 1u) % COUNT_OF(patterns));
      frame = 0;
      mode_tick = now;
      frame_tick = now;
      Leds_Show(patterns[mode].frames[0]);
    }
    else if (now - frame_tick >= patterns[mode].step_ms)
    {
      /* крок рахуємо від попереднього кадру, щоб період не плив */
      frame_tick += patterns[mode].step_ms;
      frame = (uint8_t)((frame + 1u) % patterns[mode].count);
      Leds_Show(patterns[mode].frames[frame]);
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
  HAL_GPIO_WritePin(GPIOD, LD4_GREEN_Pin|LD3_ORANGE_Pin|LD5_RED_Pin|LD6_BLUE_Pin, GPIO_PIN_RESET);

  /*Configure GPIO pin : B1_Pin */
  GPIO_InitStruct.Pin = B1_Pin;
  GPIO_InitStruct.Mode = GPIO_MODE_IT_RISING;
  GPIO_InitStruct.Pull = GPIO_NOPULL;
  HAL_GPIO_Init(B1_GPIO_Port, &GPIO_InitStruct);

  /*Configure GPIO pins : LD4_GREEN_Pin LD3_ORANGE_Pin LD5_RED_Pin LD6_BLUE_Pin */
  GPIO_InitStruct.Pin = LD4_GREEN_Pin|LD3_ORANGE_Pin|LD5_RED_Pin|LD6_BLUE_Pin;
  GPIO_InitStruct.Mode = GPIO_MODE_OUTPUT_PP;
  GPIO_InitStruct.Pull = GPIO_NOPULL;
  GPIO_InitStruct.Speed = GPIO_SPEED_FREQ_LOW;
  HAL_GPIO_Init(GPIOD, &GPIO_InitStruct);

  /* EXTI interrupt init*/
  HAL_NVIC_SetPriority(EXTI0_IRQn, 0, 0);
  HAL_NVIC_EnableIRQ(EXTI0_IRQn);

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
  /* при помилці тактування запалюємо червоний і зависаємо */
  __disable_irq();
  GPIOD->BSRR = LD5_RED_Pin;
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
