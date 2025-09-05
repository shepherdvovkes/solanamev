"""
Real-time Data Collector for Solana MEV Dashboard
Collects data from Solana blockchain and stores it in PostgreSQL database
"""

import asyncio
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import os
from dotenv import load_dotenv

from loguru import logger
from simple_real_monitor import SimpleRealMonitor
from database import data_repository, db_manager

# Загружаем переменные окружения
load_dotenv()

class SolanaDataCollector:
    """Сборщик данных Solana в реальном времени"""
    
    def __init__(self, use_testnet: bool = True):
        self.monitor = SimpleRealMonitor(use_testnet=use_testnet)
        self.is_running = False
        self.collection_interval = int(os.getenv('COLLECTION_INTERVAL', 2))  # seconds
        self.batch_size = int(os.getenv('BATCH_SIZE', 10))
        self.max_retries = int(os.getenv('MAX_RETRIES', 3))
        self.retry_delay = int(os.getenv('RETRY_DELAY', 5))  # seconds
        
        # Статистика сбора данных
        self.stats = {
            'total_collections': 0,
            'successful_collections': 0,
            'failed_collections': 0,
            'last_collection_time': None,
            'last_error': None,
            'start_time': None
        }
        
        # Кэш для батчевой обработки
        self.pending_data = {
            'network_stats': [],
            'validator_stats': [],
            'supply_stats': [],
            'network_health': [],
            'blocks': [],
            'transactions': [],
            'memory_pool': []
        }
        
        logger.info(f"🎯 Data collector initialized (testnet: {use_testnet}, interval: {self.collection_interval}s)")
    
    async def start(self):
        """Запуск сборщика данных"""
        if self.is_running:
            logger.warning("⚠️ Data collector is already running")
            return
        
        self.is_running = True
        self.stats['start_time'] = datetime.now()
        
        logger.info("🚀 Starting Solana data collector...")
        
        try:
            # Проверяем соединение с базой данных
            if not await db_manager.health_check():
                logger.error("❌ Database connection failed")
                return
            
            # Обновляем статус системы
            await data_repository.update_system_health(
                'collector', 'healthy', 'Data collector started successfully'
            )
            
            # Основной цикл сбора данных
            while self.is_running:
                try:
                    await self._collect_data_cycle()
                    await asyncio.sleep(self.collection_interval)
                except Exception as e:
                    logger.error(f"❌ Error in data collection cycle: {e}")
                    self.stats['failed_collections'] += 1
                    self.stats['last_error'] = str(e)
                    await asyncio.sleep(self.retry_delay)
                    
        except KeyboardInterrupt:
            logger.info("🛑 Data collector stopped by user")
        except Exception as e:
            logger.error(f"❌ Fatal error in data collector: {e}")
        finally:
            await self.stop()
    
    async def stop(self):
        """Остановка сборщика данных"""
        if not self.is_running:
            return
        
        self.is_running = False
        logger.info("🛑 Stopping data collector...")
        
        # Сохраняем оставшиеся данные
        await self._flush_pending_data()
        
        # Обновляем статус системы
        await data_repository.update_system_health(
            'collector', 'stopped', 'Data collector stopped'
        )
        
        logger.info("✅ Data collector stopped successfully")
    
    async def _collect_data_cycle(self):
        """Один цикл сбора данных"""
        start_time = time.time()
        
        try:
            # Обновляем данные монитора
            await self.monitor.update_stats()
            
            # Получаем статистику
            stats = self.monitor.get_stats()
            
            # Собираем данные
            await self._collect_network_data(stats)
            await self._collect_block_data(stats)
            await self._collect_transaction_data(stats)
            
            # Обновляем статистику
            self.stats['total_collections'] += 1
            self.stats['successful_collections'] += 1
            self.stats['last_collection_time'] = datetime.now()
            
            # Проверяем, нужно ли сохранить данные
            if self._should_save_data():
                await self._save_collected_data()
            
            # Логируем успешный сбор
            duration = time.time() - start_time
            logger.debug(f"✅ Data collection cycle completed in {duration:.2f}s")
            
        except Exception as e:
            logger.error(f"❌ Error in data collection cycle: {e}")
            self.stats['failed_collections'] += 1
            self.stats['last_error'] = str(e)
            raise
    
    async def _collect_network_data(self, stats: Dict):
        """Сбор данных о сети"""
        try:
            # Network stats
            if 'network_stats' in stats:
                self.pending_data['network_stats'].append(stats['network_stats'])
            
            # Validator stats
            if 'validator_stats' in stats:
                self.pending_data['validator_stats'].append(stats['validator_stats'])
            
            # Supply stats
            if 'supply_stats' in stats:
                self.pending_data['supply_stats'].append(stats['supply_stats'])
            
            # Network health
            if 'network_health' in stats:
                self.pending_data['network_health'].append(stats['network_health'])
                
        except Exception as e:
            logger.error(f"❌ Error collecting network data: {e}")
    
    async def _collect_block_data(self, stats: Dict):
        """Сбор данных о блоках"""
        try:
            if 'recent_blocks' in stats and stats['recent_blocks']:
                for block in stats['recent_blocks']:
                    self.pending_data['blocks'].append(block)
                    
        except Exception as e:
            logger.error(f"❌ Error collecting block data: {e}")
    
    async def _collect_transaction_data(self, stats: Dict):
        """Сбор данных о транзакциях"""
        try:
            if 'memory_pool_txs' in stats and stats['memory_pool_txs']:
                for tx in stats['memory_pool_txs']:
                    self.pending_data['memory_pool'].append(tx)
                    
        except Exception as e:
            logger.error(f"❌ Error collecting transaction data: {e}")
    
    def _should_save_data(self) -> bool:
        """Проверка, нужно ли сохранить накопленные данные"""
        total_pending = sum(len(data_list) for data_list in self.pending_data.values())
        return total_pending >= self.batch_size
    
    async def _save_collected_data(self):
        """Сохранение собранных данных в базу"""
        try:
            # Сохраняем данные в правильном порядке (сначала блоки, потом транзакции)
            await self._save_blocks()
            await self._save_network_stats()
            await self._save_validator_stats()
            await self._save_supply_stats()
            await self._save_network_health()
            await self._save_memory_pool()
            
            # Очищаем кэш
            self._clear_pending_data()
            
            logger.debug("✅ Collected data saved to database")
            
        except Exception as e:
            logger.error(f"❌ Error saving collected data: {e}")
            raise
    
    async def _save_blocks(self):
        """Сохранение блоков"""
        if not self.pending_data['blocks']:
            return
        
        for block in self.pending_data['blocks']:
            try:
                await data_repository.save_block(block)
                
                # Сохраняем транзакции блока
                if 'transactions' in block and block['transactions']:
                    await data_repository.save_transactions(
                        block['transactions'], 
                        block.get('slot', 0)
                    )
                    
            except Exception as e:
                logger.error(f"❌ Error saving block {block.get('slot', 'unknown')}: {e}")
    
    async def _save_network_stats(self):
        """Сохранение статистики сети"""
        if not self.pending_data['network_stats']:
            return
        
        for stats in self.pending_data['network_stats']:
            try:
                await data_repository.save_network_stats(stats)
            except Exception as e:
                logger.error(f"❌ Error saving network stats: {e}")
    
    async def _save_validator_stats(self):
        """Сохранение статистики валидаторов"""
        if not self.pending_data['validator_stats']:
            return
        
        for stats in self.pending_data['validator_stats']:
            try:
                await data_repository.save_validator_stats(stats)
            except Exception as e:
                logger.error(f"❌ Error saving validator stats: {e}")
    
    async def _save_supply_stats(self):
        """Сохранение статистики supply"""
        if not self.pending_data['supply_stats']:
            return
        
        for stats in self.pending_data['supply_stats']:
            try:
                await data_repository.save_supply_stats(stats)
            except Exception as e:
                logger.error(f"❌ Error saving supply stats: {e}")
    
    async def _save_network_health(self):
        """Сохранение метрик здоровья сети"""
        if not self.pending_data['network_health']:
            return
        
        for health in self.pending_data['network_health']:
            try:
                await data_repository.save_network_health(health)
            except Exception as e:
                logger.error(f"❌ Error saving network health: {e}")
    
    async def _save_memory_pool(self):
        """Сохранение данных memory pool"""
        if not self.pending_data['memory_pool']:
            return
        
        try:
            await data_repository.save_memory_pool_transactions(self.pending_data['memory_pool'])
        except Exception as e:
            logger.error(f"❌ Error saving memory pool data: {e}")
    
    def _clear_pending_data(self):
        """Очистка кэша накопленных данных"""
        for key in self.pending_data:
            self.pending_data[key].clear()
    
    async def _flush_pending_data(self):
        """Принудительное сохранение всех накопленных данных"""
        if any(self.pending_data.values()):
            logger.info("💾 Flushing pending data to database...")
            await self._save_collected_data()
    
    async def collect_account_info(self, address: str) -> Optional[Dict]:
        """Сбор информации об аккаунте"""
        try:
            account_info = await self.monitor.get_account_info(address)
            if account_info:
                await data_repository.save_account_info(account_info)
                return account_info
            return None
        except Exception as e:
            logger.error(f"❌ Error collecting account info for {address}: {e}")
            return None
    
    def get_collector_stats(self) -> Dict:
        """Получение статистики сборщика"""
        uptime = None
        if self.stats['start_time']:
            uptime = (datetime.now() - self.stats['start_time']).total_seconds()
        
        success_rate = 0.0
        if self.stats['total_collections'] > 0:
            success_rate = (self.stats['successful_collections'] / self.stats['total_collections']) * 100
        
        return {
            'is_running': self.is_running,
            'collection_interval': self.collection_interval,
            'uptime_seconds': uptime,
            'total_collections': self.stats['total_collections'],
            'successful_collections': self.stats['successful_collections'],
            'failed_collections': self.stats['failed_collections'],
            'success_rate': round(success_rate, 2),
            'last_collection_time': self.stats['last_collection_time'].isoformat() if self.stats['last_collection_time'] else None,
            'last_error': self.stats['last_error'],
            'pending_data_counts': {
                key: len(data_list) for key, data_list in self.pending_data.items()
            }
        }
    
    async def cleanup_old_data(self):
        """Очистка старых данных из базы"""
        try:
            await data_repository.cleanup_old_data()
            logger.info("✅ Old data cleanup completed")
        except Exception as e:
            logger.error(f"❌ Error during data cleanup: {e}")

class DataCollectorManager:
    """Менеджер сборщиков данных"""
    
    def __init__(self):
        self.collectors: Dict[str, SolanaDataCollector] = {}
        self.is_running = False
    
    async def start_collector(self, name: str, use_testnet: bool = True) -> SolanaDataCollector:
        """Запуск сборщика данных"""
        if name in self.collectors:
            logger.warning(f"⚠️ Collector '{name}' already exists")
            return self.collectors[name]
        
        collector = SolanaDataCollector(use_testnet=use_testnet)
        self.collectors[name] = collector
        
        # Запускаем сборщик в фоновой задаче
        asyncio.create_task(collector.start())
        
        logger.info(f"🚀 Started data collector: {name}")
        return collector
    
    async def stop_collector(self, name: str):
        """Остановка сборщика данных"""
        if name not in self.collectors:
            logger.warning(f"⚠️ Collector '{name}' not found")
            return
        
        await self.collectors[name].stop()
        del self.collectors[name]
        logger.info(f"🛑 Stopped data collector: {name}")
    
    async def stop_all_collectors(self):
        """Остановка всех сборщиков"""
        for name in list(self.collectors.keys()):
            await self.stop_collector(name)
    
    def get_collector(self, name: str) -> Optional[SolanaDataCollector]:
        """Получение сборщика по имени"""
        return self.collectors.get(name)
    
    def get_all_collectors_stats(self) -> Dict:
        """Получение статистики всех сборщиков"""
        return {
            name: collector.get_collector_stats()
            for name, collector in self.collectors.items()
        }

# Глобальный менеджер сборщиков
collector_manager = DataCollectorManager()

async def start_data_collection(use_testnet: bool = True):
    """Запуск сбора данных"""
    await collector_manager.start_collector('main', use_testnet)
    logger.info("🎯 Data collection started")

async def stop_data_collection():
    """Остановка сбора данных"""
    await collector_manager.stop_all_collectors()
    logger.info("🛑 Data collection stopped")

if __name__ == "__main__":
    # Настройка логирования
    logger.add("logs/data_collector.log", rotation="1 day", retention="7 days")
    os.makedirs("logs", exist_ok=True)
    
    async def main():
        try:
            # Инициализируем базу данных
            from database import initialize_database
            await initialize_database()
            
            # Запускаем сбор данных
            await start_data_collection(use_testnet=True)
            
            # Ждем бесконечно
            while True:
                await asyncio.sleep(60)
                
        except KeyboardInterrupt:
            logger.info("🛑 Stopping data collector...")
        except Exception as e:
            logger.error(f"❌ Fatal error: {e}")
        finally:
            await stop_data_collection()
            from database import close_database
            await close_database()
    
    asyncio.run(main())
