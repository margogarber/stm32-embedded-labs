/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : main.h
  * @brief          : Lab5 - USART, керування світлодіодами з ПК
  ******************************************************************************
  */
/* USER CODE END Header */

#ifndef __MAIN_H
#define __MAIN_H

#ifdef __cplusplus
extern "C" {
#endif

#include "stm32f4xx_hal.h"

/* USER CODE BEGIN Includes */

/* USER CODE END Includes */

void Error_Handler(void);

/* Private defines -----------------------------------------------------------*/
#define USART3_TX_Pin GPIO_PIN_8
#define USART3_TX_GPIO_Port GPIOD
#define USART3_RX_Pin GPIO_PIN_9
#define USART3_RX_GPIO_Port GPIOD
#define LD4_GREEN_Pin GPIO_PIN_12
#define LD4_GREEN_GPIO_Port GPIOD
#define LD3_ORANGE_Pin GPIO_PIN_13
#define LD3_ORANGE_GPIO_Port GPIOD
#define LD5_RED_Pin GPIO_PIN_14
#define LD5_RED_GPIO_Port GPIOD
#define LD6_BLUE_Pin GPIO_PIN_15
#define LD6_BLUE_GPIO_Port GPIOD

/* USER CODE BEGIN Private defines */

/* USER CODE END Private defines */

#ifdef __cplusplus
}
#endif

#endif /* __MAIN_H */
