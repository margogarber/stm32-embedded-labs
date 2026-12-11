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
#define I2S3_WS_Pin GPIO_PIN_4
#define I2S3_WS_GPIO_Port GPIOA
#define I2S3_MCK_Pin GPIO_PIN_7
#define I2S3_MCK_GPIO_Port GPIOC
#define I2S3_SCK_Pin GPIO_PIN_10
#define I2S3_SCK_GPIO_Port GPIOC
#define I2S3_SD_Pin GPIO_PIN_12
#define I2S3_SD_GPIO_Port GPIOC
#define AUDIO_RST_Pin GPIO_PIN_4
#define AUDIO_RST_GPIO_Port GPIOD
#define AUDIO_SCL_Pin GPIO_PIN_6
#define AUDIO_SCL_GPIO_Port GPIOB
#define AUDIO_SDA_Pin GPIO_PIN_9
#define AUDIO_SDA_GPIO_Port GPIOB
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
