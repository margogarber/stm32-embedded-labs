/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : main.c
  * @brief          : Lab1 - Hello World. Гірлянда на 4 світлодіодах PD12..PD15
  ******************************************************************************
  * Плата: STM32F407G-DISC1 (STM32F407VG), HAL.
  * LD4 зелений PD12, LD3 оранжевий PD13, LD5 червоний PD14, LD6 синій PD15.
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
/* Один крок гірлянди: які світлодіоди горять і скільки тримати стан */
typedef struct
{
  uint8_t  mask;      /* біт0 зелений, біт1 оранжевий, біт2 червоний, біт3 синій */
  uint16_t delay_ms;
} GarlandStep;
/* USER CODE END PTD */

/* Private define ------------------------------------------------------------*/
/* USER CODE BEGIN PD */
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
#define STEPS_COUNT(a) (sizeof(a) / sizeof((a)[0]))
/* USER CODE END PM */

/* Private variables ---------------------------------------------------------*/

/* USER CODE BEGIN PV */
/* Алгоритм гірлянди, один повний цикл.
   1) біжучий вогник по колу G-O-R-B, два оберти
   2) те саме у зворотний бік
   3) наповнення по одному і гасіння по одному
   4) пари навхрест: G+R / O+B
   5) усі разом блимають тричі */
static const GarlandStep garland[] =
{
  /* 1. біжучий вогник за годинниковою стрілкою (на платі G-O-R-B іде по колу) */
  {LED_G, 150}, {LED_O, 150}, {LED_R, 150}, {LED_B, 150},
  {LED_G, 150}, {LED_O, 150}, {LED_R, 150}, {LED_B, 150},
  /* 2. проти годинникової */
  {LED_B, 150}, {LED_R, 150}, {LED_O, 150}, {LED_G, 150},
  {LED_B, 150}, {LED_R, 150}, {LED_O, 150}, {LED_G, 150},
  /* 3. наповнення і гасіння */
  {LED_G, 200},
  {LED_G | LED_O, 200},
  {LED_G | LED_O | LED_R, 200},
  {LED_ALL, 200},
  {LED_O | LED_R | LED_B, 200},
  {LED_R | LED_B, 200},
  {LED_B, 200},
  {0, 200},
  /* 4. пари навхрест */
  {LED_G | LED_R, 250}, {LED_O | LED_B, 250},
  {LED_G | LED_R, 250}, {LED_O | LED_B, 250},
  /* 5. усі разом */
  {LED_ALL, 300}, {0, 300},
  {LED_ALL, 300}, {0, 300},
  {LED_ALL, 300}, {0, 500},
};
/* USER CODE END PV */

/* Private function prototypes -----------------------------------------------*/
void SystemClock_Config(void);
static void MX_GPIO_Init(void);
/* USER CODE BEGIN PFP */
static void Garland_Show(uint8_t mask);
/* USER CODE END PFP */

/* Private user code ---------------------------------------------------------*/
/* USER CODE BEGIN 0 */
/* Виставляє стан усіх чотирьох LED одним записом у BSRR:
   молодші 16 біт вмикають піни, старші вимикають */
static void Garland_Show(uint8_t mask)
{
  uint32_t on  = ((uint32_t)(mask & LED_ALL)) << LED_SHIFT;
  uint32_t off = LED_PINS & ~on;
  GPIOD->BSRR = on | (off << 16);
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
  size_t step = 0;
  /* USER CODE END 2 */

  /* Infinite loop */
  /* USER CODE BEGIN WHILE */
  while (1)
  {
    /* USER CODE END WHILE */

    /* USER CODE BEGIN 3 */
    Garland_Show(garland[step].mask);
    HAL_Delay(garland[step].delay_ms);

    step++;
    if (step >= STEPS_COUNT(garland))
    {
      step = 0;   /* цикл повторюється безкінечно */
    }
  }
  /* USER CODE END 3 */
}

/**
  * @brief System Clock Configuration
  * HSE 8 МГц -> PLL -> SYSCLK 168 МГц, AHB 168, APB1 42, APB2 84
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
  __HAL_RCC_GPIOD_CLK_ENABLE();

  /*Configure GPIO pin Output Level */
  HAL_GPIO_WritePin(GPIOD, LD4_GREEN_Pin|LD3_ORANGE_Pin|LD5_RED_Pin|LD6_BLUE_Pin, GPIO_PIN_RESET);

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
