"""
Data Validation and Correction System for Solana MEV Dashboard
Implements algorithms to prevent data corruption and fix incorrect data
"""

import asyncio
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
import statistics
from dataclasses import dataclass
from enum import Enum

from loguru import logger
from database import data_repository, db_manager

class ValidationStatus(Enum):
    """Статусы валидации"""
    VALID = "valid"
    WARNING = "warning"
    ERROR = "error"
    CORRECTED = "corrected"

@dataclass
class ValidationResult:
    """Результат валидации"""
    status: ValidationStatus
    message: str
    corrected_data: Optional[Dict] = None
    confidence: float = 1.0

class DataValidator:
    """Валидатор данных Solana"""
    
    def __init__(self):
        # Пороговые значения для валидации
        self.thresholds = {
            'tps': {'min': 0, 'max': 10000, 'warning_max': 5000},
            'block_time': {'min': 0.1, 'max': 10.0, 'warning_min': 0.2, 'warning_max': 1.0},
            'slot': {'min': 0, 'max': 2**63 - 1},
            'epoch': {'min': 0, 'max': 2**32 - 1},
            'validators': {'min': 0, 'max': 10000, 'warning_min': 100},
            'supply': {'min': 0, 'max': 1e12},  # 1 trillion SOL max
            'latency': {'min': 0, 'max': 10000, 'warning_max': 1000},  # ms
            'uptime': {'min': 0, 'max': 100, 'warning_min': 95},
            'error_rate': {'min': 0, 'max': 100, 'warning_max': 5}
        }
        
        # Кэш для статистического анализа
        self.historical_data = {
            'tps': [],
            'block_time': [],
            'latency': [],
            'uptime': []
        }
        
        # Настройки валидации
        self.history_window = 100  # Количество записей для анализа
        self.outlier_threshold = 3.0  # Стандартные отклонения для определения выбросов
        self.correction_enabled = True
        
        logger.info("🔍 Data validator initialized")
    
    async def validate_network_stats(self, data: Dict) -> ValidationResult:
        """Валидация статистики сети"""
        try:
            issues = []
            corrected_data = data.copy()
            
            # Валидация TPS
            tps = data.get('tps', 0)
            if tps < self.thresholds['tps']['min']:
                issues.append(f"TPS is negative: {tps}")
                if self.correction_enabled:
                    corrected_data['tps'] = 0.0
            elif tps > self.thresholds['tps']['max']:
                issues.append(f"TPS is too high: {tps}")
                if self.correction_enabled:
                    corrected_data['tps'] = self.thresholds['tps']['warning_max']
            elif tps > self.thresholds['tps']['warning_max']:
                issues.append(f"TPS is unusually high: {tps}")
            
            # Валидация времени блока
            block_time = data.get('block_time_avg', 0.4)
            if block_time < self.thresholds['block_time']['min']:
                issues.append(f"Block time too fast: {block_time}")
                if self.correction_enabled:
                    corrected_data['block_time_avg'] = self.thresholds['block_time']['min']
            elif block_time > self.thresholds['block_time']['max']:
                issues.append(f"Block time too slow: {block_time}")
                if self.correction_enabled:
                    corrected_data['block_time_avg'] = self.thresholds['block_time']['max']
            elif (block_time < self.thresholds['block_time']['warning_min'] or 
                  block_time > self.thresholds['block_time']['warning_max']):
                issues.append(f"Block time unusual: {block_time}")
            
            # Валидация слота
            slot = data.get('current_slot', 0)
            if slot < self.thresholds['slot']['min']:
                issues.append(f"Invalid slot: {slot}")
                if self.correction_enabled:
                    # Получаем последний валидный слот
                    last_slot = await self._get_last_valid_slot()
                    corrected_data['current_slot'] = last_slot + 1 if last_slot else 0
            
            # Валидация эпохи
            epoch = data.get('epoch', 0)
            if epoch < self.thresholds['epoch']['min']:
                issues.append(f"Invalid epoch: {epoch}")
                if self.correction_enabled:
                    corrected_data['epoch'] = 0
            
            # Статистическая валидация
            stat_result = await self._validate_statistically('tps', tps)
            if stat_result.status != ValidationStatus.VALID:
                issues.append(f"TPS statistical anomaly: {stat_result.message}")
            
            stat_result = await self._validate_statistically('block_time', block_time)
            if stat_result.status != ValidationStatus.VALID:
                issues.append(f"Block time statistical anomaly: {stat_result.message}")
            
            # Определяем статус
            if not issues:
                status = ValidationStatus.VALID
                message = "Network stats are valid"
            elif any("too" in issue or "invalid" in issue for issue in issues):
                status = ValidationStatus.ERROR
                message = f"Critical issues: {'; '.join(issues)}"
            else:
                status = ValidationStatus.WARNING
                message = f"Warnings: {'; '.join(issues)}"
            
            # Обновляем исторические данные
            self._update_historical_data('tps', tps)
            self._update_historical_data('block_time', block_time)
            
            return ValidationResult(
                status=status,
                message=message,
                corrected_data=corrected_data if corrected_data != data else None,
                confidence=0.9 if status == ValidationStatus.VALID else 0.7
            )
            
        except Exception as e:
            logger.error(f"Error validating network stats: {e}")
            return ValidationResult(
                status=ValidationStatus.ERROR,
                message=f"Validation error: {str(e)}",
                confidence=0.0
            )
    
    async def validate_validator_stats(self, data: Dict) -> ValidationResult:
        """Валидация статистики валидаторов"""
        try:
            issues = []
            corrected_data = data.copy()
            
            active_validators = data.get('active_validators', 0)
            delinquent_validators = data.get('delinquent_validators', 0)
            total_validators = data.get('total_validators', 0)
            participation = data.get('network_participation', 0.0)
            
            # Валидация количества валидаторов
            if active_validators < 0:
                issues.append(f"Negative active validators: {active_validators}")
                if self.correction_enabled:
                    corrected_data['active_validators'] = 0
            
            if delinquent_validators < 0:
                issues.append(f"Negative delinquent validators: {delinquent_validators}")
                if self.correction_enabled:
                    corrected_data['delinquent_validators'] = 0
            
            if total_validators < 0:
                issues.append(f"Negative total validators: {total_validators}")
                if self.correction_enabled:
                    corrected_data['total_validators'] = 0
            
            # Проверка логической согласованности
            calculated_total = active_validators + delinquent_validators
            if total_validators != calculated_total and total_validators > 0:
                issues.append(f"Total validators mismatch: {total_validators} vs {calculated_total}")
                if self.correction_enabled:
                    corrected_data['total_validators'] = calculated_total
            
            # Валидация участия в сети
            if participation < 0 or participation > 100:
                issues.append(f"Invalid participation rate: {participation}%")
                if self.correction_enabled:
                    corrected_data['network_participation'] = max(0, min(100, participation))
            
            # Проверка минимального количества валидаторов
            if active_validators < self.thresholds['validators']['warning_min']:
                issues.append(f"Low validator count: {active_validators}")
            
            # Определяем статус
            if not issues:
                status = ValidationStatus.VALID
                message = "Validator stats are valid"
            elif any("negative" in issue or "invalid" in issue for issue in issues):
                status = ValidationStatus.ERROR
                message = f"Critical issues: {'; '.join(issues)}"
            else:
                status = ValidationStatus.WARNING
                message = f"Warnings: {'; '.join(issues)}"
            
            return ValidationResult(
                status=status,
                message=message,
                corrected_data=corrected_data if corrected_data != data else None,
                confidence=0.9 if status == ValidationStatus.VALID else 0.7
            )
            
        except Exception as e:
            logger.error(f"Error validating validator stats: {e}")
            return ValidationResult(
                status=ValidationStatus.ERROR,
                message=f"Validation error: {str(e)}",
                confidence=0.0
            )
    
    async def validate_supply_stats(self, data: Dict) -> ValidationResult:
        """Валидация статистики supply"""
        try:
            issues = []
            corrected_data = data.copy()
            
            total_supply = data.get('total_supply')
            circulating_supply = data.get('circulating_supply')
            non_circulating_supply = data.get('non_circulating_supply')
            
            # Валидация только если данные присутствуют
            if total_supply is not None:
                if total_supply < 0:
                    issues.append(f"Negative total supply: {total_supply}")
                    if self.correction_enabled:
                        corrected_data['total_supply'] = None
                elif total_supply > self.thresholds['supply']['max']:
                    issues.append(f"Total supply too high: {total_supply}")
                    if self.correction_enabled:
                        corrected_data['total_supply'] = self.thresholds['supply']['max']
            
            if circulating_supply is not None:
                if circulating_supply < 0:
                    issues.append(f"Negative circulating supply: {circulating_supply}")
                    if self.correction_enabled:
                        corrected_data['circulating_supply'] = None
                elif circulating_supply > self.thresholds['supply']['max']:
                    issues.append(f"Circulating supply too high: {circulating_supply}")
                    if self.correction_enabled:
                        corrected_data['circulating_supply'] = self.thresholds['supply']['max']
            
            if non_circulating_supply is not None:
                if non_circulating_supply < 0:
                    issues.append(f"Negative non-circulating supply: {non_circulating_supply}")
                    if self.correction_enabled:
                        corrected_data['non_circulating_supply'] = None
            
            # Проверка логической согласованности
            if (total_supply is not None and circulating_supply is not None and 
                non_circulating_supply is not None):
                calculated_total = circulating_supply + non_circulating_supply
                if abs(total_supply - calculated_total) > 0.001:  # Допуск на округление
                    issues.append(f"Supply mismatch: {total_supply} vs {calculated_total}")
                    if self.correction_enabled:
                        corrected_data['total_supply'] = calculated_total
            
            # Определяем статус
            if not issues:
                status = ValidationStatus.VALID
                message = "Supply stats are valid"
            elif any("negative" in issue or "too high" in issue for issue in issues):
                status = ValidationStatus.ERROR
                message = f"Critical issues: {'; '.join(issues)}"
            else:
                status = ValidationStatus.WARNING
                message = f"Warnings: {'; '.join(issues)}"
            
            return ValidationResult(
                status=status,
                message=message,
                corrected_data=corrected_data if corrected_data != data else None,
                confidence=0.9 if status == ValidationStatus.VALID else 0.7
            )
            
        except Exception as e:
            logger.error(f"Error validating supply stats: {e}")
            return ValidationResult(
                status=ValidationStatus.ERROR,
                message=f"Validation error: {str(e)}",
                confidence=0.0
            )
    
    async def validate_network_health(self, data: Dict) -> ValidationResult:
        """Валидация метрик здоровья сети"""
        try:
            issues = []
            corrected_data = data.copy()
            
            uptime = data.get('uptime', 99.9)
            latency = data.get('latency', 0.0)
            error_rate = data.get('error_rate', 0.0)
            
            # Валидация uptime
            if uptime < self.thresholds['uptime']['min'] or uptime > self.thresholds['uptime']['max']:
                issues.append(f"Invalid uptime: {uptime}%")
                if self.correction_enabled:
                    corrected_data['uptime'] = max(self.thresholds['uptime']['min'], 
                                                 min(self.thresholds['uptime']['max'], uptime))
            elif uptime < self.thresholds['uptime']['warning_min']:
                issues.append(f"Low uptime: {uptime}%")
            
            # Валидация latency
            if latency < self.thresholds['latency']['min'] or latency > self.thresholds['latency']['max']:
                issues.append(f"Invalid latency: {latency}ms")
                if self.correction_enabled:
                    corrected_data['latency'] = max(self.thresholds['latency']['min'], 
                                                  min(self.thresholds['latency']['max'], latency))
            elif latency > self.thresholds['latency']['warning_max']:
                issues.append(f"High latency: {latency}ms")
            
            # Валидация error rate
            if error_rate < self.thresholds['error_rate']['min'] or error_rate > self.thresholds['error_rate']['max']:
                issues.append(f"Invalid error rate: {error_rate}%")
                if self.correction_enabled:
                    corrected_data['error_rate'] = max(self.thresholds['error_rate']['min'], 
                                                     min(self.thresholds['error_rate']['max'], error_rate))
            elif error_rate > self.thresholds['error_rate']['warning_max']:
                issues.append(f"High error rate: {error_rate}%")
            
            # Статистическая валидация
            stat_result = await self._validate_statistically('latency', latency)
            if stat_result.status != ValidationStatus.VALID:
                issues.append(f"Latency statistical anomaly: {stat_result.message}")
            
            stat_result = await self._validate_statistically('uptime', uptime)
            if stat_result.status != ValidationStatus.VALID:
                issues.append(f"Uptime statistical anomaly: {stat_result.message}")
            
            # Обновляем исторические данные
            self._update_historical_data('latency', latency)
            self._update_historical_data('uptime', uptime)
            
            # Определяем статус
            if not issues:
                status = ValidationStatus.VALID
                message = "Network health is valid"
            elif any("invalid" in issue or "high" in issue for issue in issues):
                status = ValidationStatus.ERROR
                message = f"Critical issues: {'; '.join(issues)}"
            else:
                status = ValidationStatus.WARNING
                message = f"Warnings: {'; '.join(issues)}"
            
            return ValidationResult(
                status=status,
                message=message,
                corrected_data=corrected_data if corrected_data != data else None,
                confidence=0.9 if status == ValidationStatus.VALID else 0.7
            )
            
        except Exception as e:
            logger.error(f"Error validating network health: {e}")
            return ValidationResult(
                status=ValidationStatus.ERROR,
                message=f"Validation error: {str(e)}",
                confidence=0.0
            )
    
    async def validate_transaction(self, data: Dict) -> ValidationResult:
        """Валидация транзакции"""
        try:
            issues = []
            corrected_data = data.copy()
            
            fee = data.get('fee', 5000)
            compute_units = data.get('compute_units', 1000)
            success = data.get('success', True)
            
            # Валидация комиссии
            if fee < 0:
                issues.append(f"Negative transaction fee: {fee}")
                if self.correction_enabled:
                    corrected_data['fee'] = 5000  # Стандартная комиссия
            
            # Валидация compute units
            if compute_units <= 0:
                issues.append(f"Invalid compute units: {compute_units}")
                if self.correction_enabled:
                    corrected_data['compute_units'] = 1000  # Стандартное значение
            
            # Определяем статус
            if not issues:
                status = ValidationStatus.VALID
                message = "Transaction is valid"
            else:
                status = ValidationStatus.ERROR
                message = f"Critical issues: {'; '.join(issues)}"
            
            return ValidationResult(
                status=status,
                message=message,
                corrected_data=corrected_data if corrected_data != data else None,
                confidence=0.9 if status == ValidationStatus.VALID else 0.7
            )
            
        except Exception as e:
            logger.error(f"Error validating transaction: {e}")
            return ValidationResult(
                status=ValidationStatus.ERROR,
                message=f"Validation error: {str(e)}",
                confidence=0.0
            )
    
    async def _validate_statistically(self, metric: str, value: float) -> ValidationResult:
        """Статистическая валидация на основе исторических данных"""
        try:
            if metric not in self.historical_data or len(self.historical_data[metric]) < 10:
                return ValidationResult(ValidationStatus.VALID, "Insufficient historical data")
            
            history = self.historical_data[metric]
            mean = statistics.mean(history)
            stdev = statistics.stdev(history) if len(history) > 1 else 0
            
            if stdev == 0:
                return ValidationResult(ValidationStatus.VALID, "No variation in historical data")
            
            # Проверяем на выбросы
            z_score = abs(value - mean) / stdev
            if z_score > self.outlier_threshold:
                return ValidationResult(
                    ValidationStatus.WARNING,
                    f"Statistical outlier: z-score {z_score:.2f} (value: {value}, mean: {mean:.2f}, std: {stdev:.2f})"
                )
            
            return ValidationResult(ValidationStatus.VALID, "Statistically normal")
            
        except Exception as e:
            logger.error(f"Error in statistical validation: {e}")
            return ValidationResult(ValidationStatus.VALID, "Statistical validation failed")
    
    def _update_historical_data(self, metric: str, value: float):
        """Обновление исторических данных"""
        if metric in self.historical_data:
            self.historical_data[metric].append(value)
            # Ограничиваем размер истории
            if len(self.historical_data[metric]) > self.history_window:
                self.historical_data[metric] = self.historical_data[metric][-self.history_window:]
    
    async def _get_last_valid_slot(self) -> Optional[int]:
        """Получение последнего валидного слота из базы данных"""
        try:
            query = "SELECT MAX(current_slot) FROM network_stats WHERE current_slot > 0"
            result = await data_repository.db.execute_scalar(query)
            return result
        except Exception as e:
            logger.error(f"Error getting last valid slot: {e}")
            return None
    
    async def log_validation_result(self, table_name: str, record_id: str, 
                                  validation_type: str, result: ValidationResult, 
                                  original_data: Dict):
        """Логирование результата валидации"""
        try:
            query = """
                INSERT INTO data_validation_log 
                (table_name, record_id, validation_type, validation_status, 
                 error_message, corrected_data, original_data)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
            """
            
            await data_repository.db.execute_command(
                query,
                table_name,
                record_id,
                validation_type,
                result.status.value,
                result.message,
                json.dumps(result.corrected_data) if result.corrected_data else None,
                json.dumps(original_data)
            )
            
        except Exception as e:
            logger.error(f"Error logging validation result: {e}")

class DataCorrectionEngine:
    """Движок исправления данных"""
    
    def __init__(self, validator: DataValidator):
        self.validator = validator
        self.correction_rules = {
            'network_stats': self._correct_network_stats,
            'validator_stats': self._correct_validator_stats,
            'supply_stats': self._correct_supply_stats,
            'network_health': self._correct_network_health,
            'transactions': self._correct_transaction
        }
        
        logger.info("🔧 Data correction engine initialized")
    
    async def correct_data(self, table_name: str, data: Dict) -> Tuple[Dict, ValidationResult]:
        """Исправление данных на основе правил"""
        try:
            if table_name not in self.correction_rules:
                return data, ValidationResult(
                    ValidationStatus.VALID, 
                    "No correction rules for this table"
                )
            
            correction_func = self.correction_rules[table_name]
            corrected_data, result = await correction_func(data)
            
            return corrected_data, result
            
        except Exception as e:
            logger.error(f"Error correcting data: {e}")
            return data, ValidationResult(
                ValidationStatus.ERROR,
                f"Correction error: {str(e)}"
            )
    
    async def _correct_network_stats(self, data: Dict) -> Tuple[Dict, ValidationResult]:
        """Исправление статистики сети"""
        corrected_data = data.copy()
        issues = []
        
        # Исправляем отрицательные значения
        if corrected_data.get('tps', 0) < 0:
            corrected_data['tps'] = 0.0
            issues.append("Fixed negative TPS")
        
        if corrected_data.get('current_slot', 0) < 0:
            # Получаем последний валидный слот
            last_slot = await self.validator._get_last_valid_slot()
            corrected_data['current_slot'] = last_slot + 1 if last_slot else 0
            issues.append("Fixed negative slot")
        
        # Исправляем экстремальные значения
        if corrected_data.get('block_time_avg', 0.4) > 10.0:
            corrected_data['block_time_avg'] = 0.4
            issues.append("Fixed excessive block time")
        
        status = ValidationStatus.CORRECTED if issues else ValidationStatus.VALID
        message = f"Corrections applied: {'; '.join(issues)}" if issues else "No corrections needed"
        
        return corrected_data, ValidationResult(status, message, corrected_data)
    
    async def _correct_validator_stats(self, data: Dict) -> Tuple[Dict, ValidationResult]:
        """Исправление статистики валидаторов"""
        corrected_data = data.copy()
        issues = []
        
        # Исправляем отрицательные значения
        if corrected_data.get('active_validators', 0) < 0:
            corrected_data['active_validators'] = 0
            issues.append("Fixed negative active validators")
        
        if corrected_data.get('delinquent_validators', 0) < 0:
            corrected_data['delinquent_validators'] = 0
            issues.append("Fixed negative delinquent validators")
        
        # Исправляем общее количество
        active = corrected_data.get('active_validators', 0)
        delinquent = corrected_data.get('delinquent_validators', 0)
        total = corrected_data.get('total_validators', 0)
        
        if total != active + delinquent and total > 0:
            corrected_data['total_validators'] = active + delinquent
            issues.append("Fixed total validators calculation")
        
        # Исправляем participation rate
        participation = corrected_data.get('network_participation', 0.0)
        if participation < 0 or participation > 100:
            corrected_data['network_participation'] = max(0, min(100, participation))
            issues.append("Fixed participation rate")
        
        status = ValidationStatus.CORRECTED if issues else ValidationStatus.VALID
        message = f"Corrections applied: {'; '.join(issues)}" if issues else "No corrections needed"
        
        return corrected_data, ValidationResult(status, message, corrected_data)
    
    async def _correct_supply_stats(self, data: Dict) -> Tuple[Dict, ValidationResult]:
        """Исправление статистики supply"""
        corrected_data = data.copy()
        issues = []
        
        # Исправляем отрицательные значения
        for field in ['total_supply', 'circulating_supply', 'non_circulating_supply']:
            if corrected_data.get(field) is not None and corrected_data[field] < 0:
                corrected_data[field] = None
                issues.append(f"Fixed negative {field}")
        
        # Исправляем экстремальные значения
        for field in ['total_supply', 'circulating_supply', 'non_circulating_supply']:
            if corrected_data.get(field) is not None and corrected_data[field] > 1e12:
                corrected_data[field] = 1e12
                issues.append(f"Fixed excessive {field}")
        
        status = ValidationStatus.CORRECTED if issues else ValidationStatus.VALID
        message = f"Corrections applied: {'; '.join(issues)}" if issues else "No corrections needed"
        
        return corrected_data, ValidationResult(status, message, corrected_data)
    
    async def _correct_network_health(self, data: Dict) -> Tuple[Dict, ValidationResult]:
        """Исправление метрик здоровья сети"""
        corrected_data = data.copy()
        issues = []
        
        # Исправляем uptime
        uptime = corrected_data.get('uptime', 99.9)
        if uptime < 0 or uptime > 100:
            corrected_data['uptime'] = max(0, min(100, uptime))
            issues.append("Fixed uptime range")
        
        # Исправляем latency
        latency = corrected_data.get('latency', 0.0)
        if latency < 0:
            corrected_data['latency'] = 0.0
            issues.append("Fixed negative latency")
        elif latency > 10000:
            corrected_data['latency'] = 10000
            issues.append("Fixed excessive latency")
        
        # Исправляем error rate
        error_rate = corrected_data.get('error_rate', 0.0)
        if error_rate < 0 or error_rate > 100:
            corrected_data['error_rate'] = max(0, min(100, error_rate))
            issues.append("Fixed error rate range")
        
        status = ValidationStatus.CORRECTED if issues else ValidationStatus.VALID
        message = f"Corrections applied: {'; '.join(issues)}" if issues else "No corrections needed"
        
        return corrected_data, ValidationResult(status, message, corrected_data)
    
    async def _correct_transaction(self, data: Dict) -> Tuple[Dict, ValidationResult]:
        """Исправление транзакции"""
        corrected_data = data.copy()
        issues = []
        
        # Исправляем отрицательную комиссию
        if corrected_data.get('fee', 5000) < 0:
            corrected_data['fee'] = 5000
            issues.append("Fixed negative fee")
        
        # Исправляем compute units
        if corrected_data.get('compute_units', 1000) <= 0:
            corrected_data['compute_units'] = 1000
            issues.append("Fixed invalid compute units")
        
        status = ValidationStatus.CORRECTED if issues else ValidationStatus.VALID
        message = f"Corrections applied: {'; '.join(issues)}" if issues else "No corrections needed"
        
        return corrected_data, ValidationResult(status, message, corrected_data)

# Глобальные экземпляры
data_validator = DataValidator()
correction_engine = DataCorrectionEngine(data_validator)

async def validate_and_correct_data(table_name: str, data: Dict, record_id: str = None) -> Tuple[Dict, ValidationResult]:
    """Валидация и исправление данных"""
    try:
        # Валидируем данные
        if table_name == 'network_stats':
            validation_result = await data_validator.validate_network_stats(data)
        elif table_name == 'validator_stats':
            validation_result = await data_validator.validate_validator_stats(data)
        elif table_name == 'supply_stats':
            validation_result = await data_validator.validate_supply_stats(data)
        elif table_name == 'network_health':
            validation_result = await data_validator.validate_network_health(data)
        elif table_name == 'transactions':
            validation_result = await data_validator.validate_transaction(data)
        else:
            validation_result = ValidationResult(ValidationStatus.VALID, "No validation rules")
        
        # Если есть ошибки, пытаемся исправить
        if validation_result.status in [ValidationStatus.ERROR, ValidationStatus.WARNING]:
            corrected_data, correction_result = await correction_engine.correct_data(table_name, data)
            
            if correction_result.status == ValidationStatus.CORRECTED:
                # Логируем исправление
                if record_id:
                    await data_validator.log_validation_result(
                        table_name, record_id, 'correction', correction_result, data
                    )
                
                return corrected_data, correction_result
        
        # Логируем результат валидации
        if record_id and validation_result.status != ValidationStatus.VALID:
            await data_validator.log_validation_result(
                table_name, record_id, 'validation', validation_result, data
            )
        
        return data, validation_result
        
    except Exception as e:
        logger.error(f"Error in validate_and_correct_data: {e}")
        return data, ValidationResult(
            ValidationStatus.ERROR,
            f"Validation/correction error: {str(e)}"
        )
