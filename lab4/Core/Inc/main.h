/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : main.h
  * @brief          : Lab3 - Timers, ШІМ на TIM4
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

void HAL_TIM_MspPostInit(TIM_HandleTypeDef *htim);

void Error_Handler(void);

/* Private defines -----------------------------------------------------------*/
#define POT1_Pin GPIO_PIN_1
#define POT1_GPIO_Port GPIOA
#define POT2_Pin GPIO_PIN_2
#define POT2_GPIO_Port GPIOA
#define POT3_Pin GPIO_PIN_3
#define POT3_GPIO_Port GPIOA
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
