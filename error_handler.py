"""
Error Handling and Database Recovery System for Solana MEV Dashboard
Implements comprehensive error handling, recovery mechanisms, and monitoring
"""

import asyncio
import json
import time
import traceback
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
from enum import Enum
from dataclasses import dataclass
import os
from contextlib import asynccontextmanager

from loguru import logger
from database import data_repository, db_manager

class ErrorSeverity(Enum):
    """Уровни серьезности ошибок"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class ErrorCategory(Enum):
    """Категории ошибок"""
    DATABASE = "database"
    NETWORK = "network"
    VALIDATION = "validation"
    COLLECTION = "collection"
    SYSTEM = "system"
    UNKNOWN = "unknown"

@dataclass
class ErrorInfo:
    """Информация об ошибке"""
    timestamp: datetime
    category: ErrorCategory
    severity: ErrorSeverity
    message: str
    details: Dict
    component: str
    traceback: Optional[str] = None
    resolved: bool = False
    resolution_time: Optional[datetime] = None

class CircuitBreaker:
    """Circuit Breaker для предотвращения каскадных сбоев"""
    
    def __init__(self, failure_threshold: int = 5, recovery_timeout: int = 60):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.last_failure_time = None
        self.state = "closed"  # closed, open, half-open
        
    def call(self, func: Callable, *args, **kwargs):
        """Выполнение функции через circuit breaker"""
        if self.state == "open":
            if time.time() - self.last_failure_time > self.recovery_timeout:
                self.state = "half-open"
            else:
                raise Exception("Circuit breaker is open")
        
        try:
            result = func(*args, **kwargs)
            if self.state == "half-open":
                self.state = "closed"
                self.failure_count = 0
            return result
        except Exception as e:
            self.failure_count += 1
            self.last_failure_time = time.time()
            
            if self.failure_count >= self.failure_threshold:
                self.state = "open"
            
            raise e
    
    async def async_call(self, func: Callable, *args, **kwargs):
        """Асинхронное выполнение функции через circuit breaker"""
        if self.state == "open":
            if time.time() - self.last_failure_time > self.recovery_timeout:
                self.state = "half-open"
            else:
                raise Exception("Circuit breaker is open")
        
        try:
            result = await func(*args, **kwargs)
            if self.state == "half-open":
                self.state = "closed"
                self.failure_count = 0
            return result
        except Exception as e:
            self.failure_count += 1
            self.last_failure_time = time.time()
            
            if self.failure_count >= self.failure_threshold:
                self.state = "open"
            
            raise e

class RetryManager:
    """Менеджер повторных попыток"""
    
    def __init__(self, max_retries: int = 3, base_delay: float = 1.0, max_delay: float = 60.0):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
    
    async def retry_async(self, func: Callable, *args, **kwargs):
        """Асинхронное выполнение с повторными попытками"""
        last_exception = None
        
        for attempt in range(self.max_retries + 1):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                last_exception = e
                
                if attempt == self.max_retries:
                    break
                
                delay = min(self.base_delay * (2 ** attempt), self.max_delay)
                logger.warning(f"Attempt {attempt + 1} failed, retrying in {delay}s: {e}")
                await asyncio.sleep(delay)
        
        raise last_exception
    
    def retry_sync(self, func: Callable, *args, **kwargs):
        """Синхронное выполнение с повторными попытками"""
        last_exception = None
        
        for attempt in range(self.max_retries + 1):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                last_exception = e
                
                if attempt == self.max_retries:
                    break
                
                delay = min(self.base_delay * (2 ** attempt), self.max_delay)
                logger.warning(f"Attempt {attempt + 1} failed, retrying in {delay}s: {e}")
                time.sleep(delay)
        
        raise last_exception

class ErrorHandler:
    """Основной обработчик ошибок"""
    
    def __init__(self):
        self.errors: List[ErrorInfo] = []
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
        self.retry_manager = RetryManager()
        self.error_handlers: Dict[ErrorCategory, List[Callable]] = {
            category: [] for category in ErrorCategory
        }
        
        # Настройка circuit breakers
        self.circuit_breakers['database'] = CircuitBreaker(failure_threshold=3, recovery_timeout=30)
        self.circuit_breakers['network'] = CircuitBreaker(failure_threshold=5, recovery_timeout=60)
        self.circuit_breakers['validation'] = CircuitBreaker(failure_threshold=10, recovery_timeout=10)
        
        logger.info("🛡️ Error handler initialized")
    
    def register_error_handler(self, category: ErrorCategory, handler: Callable):
        """Регистрация обработчика ошибок для категории"""
        self.error_handlers[category].append(handler)
        logger.debug(f"Registered error handler for {category.value}")
    
    async def handle_error(self, error: Exception, category: ErrorCategory, 
                          severity: ErrorSeverity, component: str, 
                          details: Dict = None) -> ErrorInfo:
        """Обработка ошибки"""
        error_info = ErrorInfo(
            timestamp=datetime.now(),
            category=category,
            severity=severity,
            message=str(error),
            details=details or {},
            component=component,
            traceback=traceback.format_exc()
        )
        
        # Добавляем в список ошибок
        self.errors.append(error_info)
        
        # Ограничиваем размер списка
        if len(self.errors) > 1000:
            self.errors = self.errors[-1000:]
        
        # Логируем ошибку
        log_level = {
            ErrorSeverity.LOW: "DEBUG",
            ErrorSeverity.MEDIUM: "WARNING", 
            ErrorSeverity.HIGH: "ERROR",
            ErrorSeverity.CRITICAL: "CRITICAL"
        }
        
        logger.log(log_level[severity], f"[{category.value}] {component}: {error}")
        
        # Вызываем зарегистрированные обработчики
        for handler in self.error_handlers[category]:
            try:
                await handler(error_info)
            except Exception as handler_error:
                logger.error(f"Error in error handler: {handler_error}")
        
        # Сохраняем в базу данных
        await self._save_error_to_db(error_info)
        
        return error_info
    
    async def _save_error_to_db(self, error_info: ErrorInfo):
        """Сохранение ошибки в базу данных"""
        try:
            query = """
                INSERT INTO system_health (component, status, message, metrics, timestamp)
                VALUES ($1, $2, $3, $4, $5)
            """
            
            metrics = {
                'category': error_info.category.value,
                'severity': error_info.severity.value,
                'details': error_info.details,
                'traceback': error_info.traceback
            }
            
            status = {
                ErrorSeverity.LOW: 'warning',
                ErrorSeverity.MEDIUM: 'warning',
                ErrorSeverity.HIGH: 'error',
                ErrorSeverity.CRITICAL: 'error'
            }[error_info.severity]
            
            await data_repository.db.execute_command(
                query,
                f"{error_info.component}_error",
                status,
                error_info.message,
                json.dumps(metrics),
                error_info.timestamp
            )
            
        except Exception as e:
            logger.error(f"Failed to save error to database: {e}")
    
    def get_errors(self, category: ErrorCategory = None, 
                   severity: ErrorSeverity = None, 
                   component: str = None,
                   hours: int = 24) -> List[ErrorInfo]:
        """Получение ошибок по фильтрам"""
        cutoff_time = datetime.now() - timedelta(hours=hours)
        
        filtered_errors = [
            error for error in self.errors
            if error.timestamp > cutoff_time
        ]
        
        if category:
            filtered_errors = [e for e in filtered_errors if e.category == category]
        
        if severity:
            filtered_errors = [e for e in filtered_errors if e.severity == severity]
        
        if component:
            filtered_errors = [e for e in filtered_errors if e.component == component]
        
        return filtered_errors
    
    def get_error_stats(self, hours: int = 24) -> Dict:
        """Получение статистики ошибок"""
        errors = self.get_errors(hours=hours)
        
        stats = {
            'total_errors': len(errors),
            'by_category': {},
            'by_severity': {},
            'by_component': {},
            'recent_errors': []
        }
        
        for error in errors:
            # По категориям
            category = error.category.value
            stats['by_category'][category] = stats['by_category'].get(category, 0) + 1
            
            # По серьезности
            severity = error.severity.value
            stats['by_severity'][severity] = stats['by_severity'].get(severity, 0) + 1
            
            # По компонентам
            component = error.component
            stats['by_component'][component] = stats['by_component'].get(component, 0) + 1
        
        # Последние ошибки
        stats['recent_errors'] = [
            {
                'timestamp': error.timestamp.isoformat(),
                'category': error.category.value,
                'severity': error.severity.value,
                'component': error.component,
                'message': error.message
            }
            for error in sorted(errors, key=lambda x: x.timestamp, reverse=True)[:10]
        ]
        
        return stats

class DatabaseRecoveryManager:
    """Менеджер восстановления базы данных"""
    
    def __init__(self, error_handler: ErrorHandler):
        self.error_handler = error_handler
        self.recovery_attempts = 0
        self.max_recovery_attempts = 5
        self.recovery_delay = 30  # seconds
        
    async def check_database_health(self) -> bool:
        """Проверка здоровья базы данных"""
        try:
            health = await db_manager.health_check()
            if health:
                self.recovery_attempts = 0
                return True
            else:
                await self.error_handler.handle_error(
                    Exception("Database health check failed"),
                    ErrorCategory.DATABASE,
                    ErrorSeverity.HIGH,
                    "database_recovery"
                )
                return False
        except Exception as e:
            await self.error_handler.handle_error(
                e,
                ErrorCategory.DATABASE,
                ErrorSeverity.HIGH,
                "database_recovery"
            )
            return False
    
    async def recover_database_connection(self) -> bool:
        """Восстановление соединения с базой данных"""
        if self.recovery_attempts >= self.max_recovery_attempts:
            await self.error_handler.handle_error(
                Exception("Maximum recovery attempts reached"),
                ErrorCategory.DATABASE,
                ErrorSeverity.CRITICAL,
                "database_recovery"
            )
            return False
        
        self.recovery_attempts += 1
        
        try:
            logger.info(f"Attempting database recovery (attempt {self.recovery_attempts})")
            
            # Закрываем текущее соединение
            await db_manager.close()
            
            # Ждем перед повторной попыткой
            await asyncio.sleep(self.recovery_delay)
            
            # Инициализируем заново
            await db_manager.initialize()
            
            # Проверяем здоровье
            if await self.check_database_health():
                logger.info("Database recovery successful")
                self.recovery_attempts = 0
                return True
            else:
                logger.error("Database recovery failed - health check failed")
                return False
                
        except Exception as e:
            logger.error(f"Database recovery failed: {e}")
            await self.error_handler.handle_error(
                e,
                ErrorCategory.DATABASE,
                ErrorSeverity.HIGH,
                "database_recovery"
            )
            return False
    
    async def repair_corrupted_data(self):
        """Исправление поврежденных данных"""
        try:
            logger.info("Starting corrupted data repair")
            
            # Проверяем и исправляем поврежденные записи
            await self._repair_network_stats()
            await self._repair_validator_stats()
            await self._repair_supply_stats()
            await self._repair_network_health()
            
            logger.info("Corrupted data repair completed")
            
        except Exception as e:
            await self.error_handler.handle_error(
                e,
                ErrorCategory.DATABASE,
                ErrorSeverity.HIGH,
                "data_repair"
            )
    
    async def _repair_network_stats(self):
        """Исправление статистики сети"""
        try:
            # Удаляем записи с отрицательными значениями
            query = """
                DELETE FROM network_stats 
                WHERE current_slot < 0 OR tps < 0 OR block_time_avg < 0
            """
            await data_repository.db.execute_command(query)
            
            # Исправляем экстремальные значения
            query = """
                UPDATE network_stats 
                SET tps = LEAST(tps, 10000),
                    block_time_avg = GREATEST(0.1, LEAST(block_time_avg, 10.0))
                WHERE tps > 10000 OR block_time_avg > 10.0 OR block_time_avg < 0.1
            """
            await data_repository.db.execute_command(query)
            
        except Exception as e:
            logger.error(f"Error repairing network stats: {e}")
    
    async def _repair_validator_stats(self):
        """Исправление статистики валидаторов"""
        try:
            # Удаляем записи с отрицательными значениями
            query = """
                DELETE FROM validator_stats 
                WHERE active_validators < 0 OR delinquent_validators < 0 OR total_validators < 0
            """
            await data_repository.db.execute_command(query)
            
            # Исправляем participation rate
            query = """
                UPDATE validator_stats 
                SET network_participation = GREATEST(0, LEAST(network_participation, 100))
                WHERE network_participation < 0 OR network_participation > 100
            """
            await data_repository.db.execute_command(query)
            
        except Exception as e:
            logger.error(f"Error repairing validator stats: {e}")
    
    async def _repair_supply_stats(self):
        """Исправление статистики supply"""
        try:
            # Удаляем записи с отрицательными значениями
            query = """
                DELETE FROM supply_stats 
                WHERE (total_supply IS NOT NULL AND total_supply < 0) OR
                      (circulating_supply IS NOT NULL AND circulating_supply < 0) OR
                      (non_circulating_supply IS NOT NULL AND non_circulating_supply < 0)
            """
            await data_repository.db.execute_command(query)
            
        except Exception as e:
            logger.error(f"Error repairing supply stats: {e}")
    
    async def _repair_network_health(self):
        """Исправление метрик здоровья сети"""
        try:
            # Исправляем значения вне допустимого диапазона
            query = """
                UPDATE network_health 
                SET uptime = GREATEST(0, LEAST(uptime, 100)),
                    latency = GREATEST(0, LEAST(latency, 10000)),
                    error_rate = GREATEST(0, LEAST(error_rate, 100))
                WHERE uptime < 0 OR uptime > 100 OR
                      latency < 0 OR latency > 10000 OR
                      error_rate < 0 OR error_rate > 100
            """
            await data_repository.db.execute_command(query)
            
        except Exception as e:
            logger.error(f"Error repairing network health: {e}")

class SystemMonitor:
    """Монитор системы"""
    
    def __init__(self, error_handler: ErrorHandler, recovery_manager: DatabaseRecoveryManager):
        self.error_handler = error_handler
        self.recovery_manager = recovery_manager
        self.is_monitoring = False
        self.monitor_interval = 60  # seconds
        
    async def start_monitoring(self):
        """Запуск мониторинга системы"""
        if self.is_monitoring:
            return
        
        self.is_monitoring = True
        logger.info("🔍 Starting system monitoring")
        
        while self.is_monitoring:
            try:
                await self._monitor_cycle()
                await asyncio.sleep(self.monitor_interval)
            except Exception as e:
                await self.error_handler.handle_error(
                    e,
                    ErrorCategory.SYSTEM,
                    ErrorSeverity.MEDIUM,
                    "system_monitor"
                )
                await asyncio.sleep(self.monitor_interval)
    
    async def stop_monitoring(self):
        """Остановка мониторинга системы"""
        self.is_monitoring = False
        logger.info("🛑 System monitoring stopped")
    
    async def _monitor_cycle(self):
        """Один цикл мониторинга"""
        try:
            # Проверяем здоровье базы данных
            db_healthy = await self.recovery_manager.check_database_health()
            
            if not db_healthy:
                logger.warning("Database health check failed, attempting recovery")
                recovery_success = await self.recovery_manager.recover_database_connection()
                
                if not recovery_success:
                    await self.error_handler.handle_error(
                        Exception("Database recovery failed"),
                        ErrorCategory.DATABASE,
                        ErrorSeverity.CRITICAL,
                        "system_monitor"
                    )
            
            # Проверяем статистику ошибок
            error_stats = self.error_handler.get_error_stats(hours=1)
            
            if error_stats['total_errors'] > 50:  # Много ошибок за час
                await self.error_handler.handle_error(
                    Exception(f"High error rate: {error_stats['total_errors']} errors in last hour"),
                    ErrorCategory.SYSTEM,
                    ErrorSeverity.HIGH,
                    "system_monitor",
                    {'error_stats': error_stats}
                )
            
            # Проверяем критические ошибки
            critical_errors = self.error_handler.get_errors(
                severity=ErrorSeverity.CRITICAL, 
                hours=1
            )
            
            if critical_errors:
                await self.error_handler.handle_error(
                    Exception(f"Critical errors detected: {len(critical_errors)}"),
                    ErrorCategory.SYSTEM,
                    ErrorSeverity.CRITICAL,
                    "system_monitor",
                    {'critical_errors': len(critical_errors)}
                )
            
        except Exception as e:
            await self.error_handler.handle_error(
                e,
                ErrorCategory.SYSTEM,
                ErrorSeverity.MEDIUM,
                "system_monitor"
            )

# Глобальные экземпляры
error_handler = ErrorHandler()
recovery_manager = DatabaseRecoveryManager(error_handler)
system_monitor = SystemMonitor(error_handler, recovery_manager)

# Декораторы для обработки ошибок
def handle_errors(category: ErrorCategory, severity: ErrorSeverity = ErrorSeverity.MEDIUM, 
                 component: str = "unknown"):
    """Декоратор для обработки ошибок"""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                await error_handler.handle_error(e, category, severity, component)
                raise
        return wrapper
    return decorator

def with_retry(max_retries: int = 3):
    """Декоратор для повторных попыток"""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            retry_manager = RetryManager(max_retries=max_retries)
            return await retry_manager.retry_async(func, *args, **kwargs)
        return wrapper
    return decorator

def with_circuit_breaker(breaker_name: str):
    """Декоратор для circuit breaker"""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            if breaker_name not in error_handler.circuit_breakers:
                error_handler.circuit_breakers[breaker_name] = CircuitBreaker()
            
            breaker = error_handler.circuit_breakers[breaker_name]
            return await breaker.async_call(func, *args, **kwargs)
        return wrapper
    return decorator

async def start_error_handling():
    """Запуск системы обработки ошибок"""
    logger.info("🛡️ Starting error handling system")
    await system_monitor.start_monitoring()

async def stop_error_handling():
    """Остановка системы обработки ошибок"""
    logger.info("🛑 Stopping error handling system")
    await system_monitor.stop_monitoring()

# Регистрация обработчиков ошибок
async def database_error_handler(error_info: ErrorInfo):
    """Обработчик ошибок базы данных"""
    if error_info.severity == ErrorSeverity.CRITICAL:
        logger.critical("Critical database error detected, attempting recovery")
        await recovery_manager.recover_database_connection()

async def validation_error_handler(error_info: ErrorInfo):
    """Обработчик ошибок валидации"""
    if error_info.severity in [ErrorSeverity.HIGH, ErrorSeverity.CRITICAL]:
        logger.warning("High severity validation error, checking for data corruption")
        await recovery_manager.repair_corrupted_data()

# Регистрируем обработчики
error_handler.register_error_handler(ErrorCategory.DATABASE, database_error_handler)
error_handler.register_error_handler(ErrorCategory.VALIDATION, validation_error_handler)
