/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : main.c
  * @brief          : Lab5 - Communication interfaces (USART).
  *                   ПК (PuTTY, USB-TTL конвертор) надсилає символи по USART3,
  *                   плата вмикає і вимикає світлодіоди та відповідає рядком стану.
  ******************************************************************************
  * Плата: STM32F407G-DISC1 (STM32F407VG), HAL.
  * USART3: PD8 TX -> RX конвертора, PD9 RX <- TX конвертора, GND до GND.
  * 19200 біт/с, 8 біт, без парності, 1 стоп-біт, без керування потоком.
  * Клавіші:
  *   1 / q  зелений   LD4 PD12 увімкнути / вимкнути
  *   2 / w  оранжевий LD3 PD13 увімкнути / вимкнути
  *   3 / e  червоний  LD5 PD14 увімкнути / вимкнути
  *   4 / r  синій     LD6 PD15 увімкнути / вимкнути
  *   a      усі увімкнути
  *   z      усі вимкнути
  *   h, ?   підказка
  ******************************************************************************
  */
/* USER CODE END Header */
/* Includes ------------------------------------------------------------------*/
#include "main.h"

/* Private includes ----------------------------------------------------------*/
/* USER CODE BEGIN Includes */
#include <stdio.h>
#include <string.h>
/* USER CODE END Includes */

/* Private typedef -----------------------------------------------------------*/
/* USER CODE BEGIN PTD */
typedef struct
{
  GPIO_TypeDef *port;
  uint16_t pin;
  char key_on;      /* клавіша "увімкнути" */
  char key_off;     /* клавіша "вимкнути" */
  const char *name;
} led_t;
/* USER CODE END PTD */

/* Private define ------------------------------------------------------------*/
/* USER CODE BEGIN PD */
#define LED_COUNT      4U
#define RX_BUF_SIZE    32U    /* кільцевий буфер прийому, обов'язково степінь двійки */
#define TX_TIMEOUT_MS  100U   /* рядок у 60 символів на 19200 іде 31 мс */
/* USER CODE END PD */

/* Private macro -------------------------------------------------------------*/
/* USER CODE BEGIN PM */

/* USER CODE END PM */

/* Private variables ---------------------------------------------------------*/
UART_HandleTypeDef huart3;

/* USER CODE BEGIN PV */
static const led_t leds[LED_COUNT] =
{
  {LD4_GREEN_GPIO_Port,  LD4_GREEN_Pin,  '1', 'q', "GREEN"},
  {LD3_ORANGE_GPIO_Port, LD3_ORANGE_Pin, '2', 'w', "ORANGE"},
  {LD5_RED_GPIO_Port,    LD5_RED_Pin,    '3', 'e', "RED"},
  {LD6_BLUE_GPIO_Port,   LD6_BLUE_Pin,   '4', 'r', "BLUE"},
};

static uint8_t rx_byte;                        /* сюди HAL кладе кожен прийнятий байт */
static volatile uint8_t rx_buf[RX_BUF_SIZE];   /* байти з переривання для головного циклу */
static volatile uint8_t rx_head;               /* пише переривання */
static volatile uint8_t rx_tail;               /* читає головний цикл */

/* лічильники для Live Expressions у CubeIDE і для скрипта Renode */
volatile uint32_t rx_count;       /* скільки байтів прийнято */
volatile uint32_t cmd_count;      /* скільки команд виконано */
volatile uint32_t unknown_count;  /* невідомі клавіші */
volatile uint32_t rx_errors;      /* помилки прийому: ORE, FE, NE */
volatile uint32_t rx_overflow;    /* байти, що не влізли в буфер */
volatile uint8_t  last_key;       /* остання прийнята клавіша */
volatile uint8_t  led_mask;       /* біт 0 зелений ... біт 3 синій */
/* USER CODE END PV */

/* Private function prototypes -----------------------------------------------*/
void SystemClock_Config(void);
static void MX_GPIO_Init(void);
static void MX_USART3_UART_Init(void);
/* USER CODE BEGIN PFP */
static void uart_puts(const char *s);
static void print_help(void);
static void print_status(uint8_t key, const char *what);
static void led_set(uint32_t n, GPIO_PinState on);
static void handle_key(uint8_t key);
/* USER CODE END PFP */

/* Private user code ---------------------------------------------------------*/
/* USER CODE BEGIN 0 */

/* Передача рядка в режимі опитування: HAL пише байти в DR, поки TXE = 1 */
static void uart_puts(const char *s)
{
  HAL_UART_Transmit(&huart3, (const uint8_t *)s, (uint16_t)strlen(s), TX_TIMEOUT_MS);
}

static void print_help(void)
{
  uart_puts("\r\nSTM32F407 Lab5: LED control over USART3, 19200 8N1\r\n"
            "  1/q  GREEN  on/off\r\n"
            "  2/w  ORANGE on/off\r\n"
            "  3/e  RED    on/off\r\n"
            "  4/r  BLUE   on/off\r\n"
            "  a    all on\r\n"
            "  z    all off\r\n"
            "  h    help\r\n");
}

/* Відповідь на кожну клавішу: що зроблено і стан усіх чотирьох світлодіодів */
static void print_status(uint8_t key, const char *what)
{
  char line[64];
  char k[5];

  if (key >= 0x20U && key < 0x7FU)
  {
    k[0] = (char)key;
    k[1] = '\0';
  }
  else
  {
    snprintf(k, sizeof(k), "0x%02X", key);  /* керувальні символи показуємо кодом */
  }
  snprintf(line, sizeof(line), "%s: %-10s G:%u O:%u R:%u B:%u\r\n", k, what,
           (led_mask >> 0) & 1U, (led_mask >> 1) & 1U, (led_mask >> 2) & 1U, (led_mask >> 3) & 1U);
  uart_puts(line);
}

static void led_set(uint32_t n, GPIO_PinState on)
{
  HAL_GPIO_WritePin(leds[n].port, leds[n].pin, on);  /* запис у BSRR */
  if (on == GPIO_PIN_SET)
  {
    led_mask |= (uint8_t)(1U << n);
  }
  else
  {
    led_mask &= (uint8_t)~(1U << n);
  }
}

/* Одна клавіша - одна дія */
static void handle_key(uint8_t key)
{
  char what[12];
  uint8_t c = key;

  if (c >= 'A' && c <= 'Z')
  {
    c = (uint8_t)(c - 'A' + 'a');   /* Caps Lock не заважає */
  }
  if (c == '\r' || c == '\n' || c == ' ')
  {
    return;                         /* Enter і пробіл мовчки пропускаємо */
  }
  last_key = key;

  for (uint32_t n = 0; n < LED_COUNT; n++)
  {
    if (c == (uint8_t)leds[n].key_on || c == (uint8_t)leds[n].key_off)
    {
      GPIO_PinState on = (c == (uint8_t)leds[n].key_on) ? GPIO_PIN_SET : GPIO_PIN_RESET;
      led_set(n, on);
      snprintf(what, sizeof(what), "%s %s", leds[n].name, on ? "on" : "off");
      cmd_count++;
      print_status(key, what);
      return;
    }
  }

  switch (c)
  {
    case 'a':
      for (uint32_t n = 0; n < LED_COUNT; n++)
      {
        led_set(n, GPIO_PIN_SET);
      }
      cmd_count++;
      print_status(key, "all on");
      break;
    case 'z':
      for (uint32_t n = 0; n < LED_COUNT; n++)
      {
        led_set(n, GPIO_PIN_RESET);
      }
      cmd_count++;
      print_status(key, "all off");
      break;
    case 'h':
    case '?':
      cmd_count++;
      print_help();
      break;
    default:
      unknown_count++;
      print_status(key, "unknown");
      break;
  }
}

/* Байт прийнято (RXNE): кладемо в буфер і одразу чекаємо наступний */
void HAL_UART_RxCpltCallback(UART_HandleTypeDef *huart)
{
  if (huart->Instance == USART3)
  {
    uint8_t next = (uint8_t)((rx_head + 1U) & (RX_BUF_SIZE - 1U));
    if (next != rx_tail)
    {
      rx_buf[rx_head] = rx_byte;
      rx_head = next;
    }
    else
    {
      rx_overflow++;
    }
    rx_count++;
    HAL_UART_Receive_IT(&huart3, &rx_byte, 1);
  }
}

/* Помилка кадру, шум або переповнення: рахуємо і знову вмикаємо прийом */
void HAL_UART_ErrorCallback(UART_HandleTypeDef *huart)
{
  if (huart->Instance == USART3)
  {
    rx_errors++;
    HAL_UART_Receive_IT(&huart3, &rx_byte, 1);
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
  MX_USART3_UART_Init();
  /* USER CODE BEGIN 2 */
  print_help();
  print_status('h', "ready");
  /* прийом по одному байту через переривання */
  if (HAL_UART_Receive_IT(&huart3, &rx_byte, 1) != HAL_OK)
  {
    Error_Handler();
  }
  /* USER CODE END 2 */

  /* Infinite loop */
  /* USER CODE BEGIN WHILE */
  while (1)
  {
    /* USER CODE END WHILE */

    /* USER CODE BEGIN 3 */
    /* обробляємо все, що накопичилося в буфері */
    while (rx_tail != rx_head)
    {
      uint8_t key = rx_buf[rx_tail];
      rx_tail = (uint8_t)((rx_tail + 1U) & (RX_BUF_SIZE - 1U));
      handle_key(key);
    }
    __WFI();  /* спимо до переривання: USART3 або SysTick */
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
  * @brief USART3 Initialization Function
  * @param None
  * @retval None
  */
static void MX_USART3_UART_Init(void)
{

  /* USER CODE BEGIN USART3_Init 0 */
  /* PCLK1 = 42 МГц, оверсемплінг 16: USARTDIV = 42000000 / (16 * 19200) = 136,72.
     HAL пише в BRR 136 << 4 | 11 = 0x88B, реальна швидкість 42000000 / 2187 = 19204,4 біт/с (+0,02 %) */
  /* USER CODE END USART3_Init 0 */

  /* USER CODE BEGIN USART3_Init 1 */

  /* USER CODE END USART3_Init 1 */
  huart3.Instance = USART3;
  huart3.Init.BaudRate = 19200;
  huart3.Init.WordLength = UART_WORDLENGTH_8B;
  huart3.Init.StopBits = UART_STOPBITS_1;
  huart3.Init.Parity = UART_PARITY_NONE;
  huart3.Init.Mode = UART_MODE_TX_RX;
  huart3.Init.HwFlowCtl = UART_HWCONTROL_NONE;
  huart3.Init.OverSampling = UART_OVERSAMPLING_16;
  if (HAL_UART_Init(&huart3) != HAL_OK)
  {
    Error_Handler();
  }
  /* USER CODE BEGIN USART3_Init 2 */
  /* CR1: UE, TE, RE; M = 0 (8 біт), PCE = 0; CR2: STOP = 00 (1 стоп-біт); CR3: без RTS/CTS */
  /* USER CODE END USART3_Init 2 */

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
  /* помилка ініціалізації: горять усі чотири світлодіоди */
  __disable_irq();
  GPIOD->BSRR = LD4_GREEN_Pin | LD3_ORANGE_Pin | LD5_RED_Pin | LD6_BLUE_Pin;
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
