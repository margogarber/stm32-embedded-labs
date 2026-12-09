/* USER CODE BEGIN Header */
/**
  * @file    stm32f4xx_it.c
  * @brief   Обробники переривань ядра
  */
/* USER CODE END Header */

#include "main.h"
#include "stm32f4xx_it.h"

void NMI_Handler(void)        { while (1) {} }
void HardFault_Handler(void)  { while (1) {} }
void MemManage_Handler(void)  { while (1) {} }
void BusFault_Handler(void)   { while (1) {} }
void UsageFault_Handler(void) { while (1) {} }
void SVC_Handler(void)        { }
void DebugMon_Handler(void)   { }
void PendSV_Handler(void)     { }

/* SysTick: тік HAL кожну 1 мс, на ньому працює HAL_Delay */
void SysTick_Handler(void)
{
  HAL_IncTick();
}
