"""
Database module for Solana MEV Dashboard
Handles all database operations with PostgreSQL
"""

import asyncio
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
import os
from contextlib import asynccontextmanager
from dotenv import load_dotenv

import asyncpg
import asyncpg.pool
from loguru import logger

# Загружаем переменные окружения
load_dotenv()

class DatabaseManager:
    """Менеджер базы данных для Solana Dashboard"""
    
    def __init__(self):
        self.pool: Optional[asyncpg.Pool] = None
        self.connection_params = {
            'host': os.getenv('DB_HOST', 'localhost'),
            'port': int(os.getenv('DB_PORT', 5432)),
            'database': os.getenv('DB_NAME', 'solana_dashboard'),
            'user': os.getenv('DB_USER', 'solana_user'),
            'password': os.getenv('DB_PASSWORD', 'solana_password_2024'),
            'min_size': int(os.getenv('DB_MIN_CONNECTIONS', 5)),
            'max_size': int(os.getenv('DB_MAX_CONNECTIONS', 20)),
            'command_timeout': int(os.getenv('DB_COMMAND_TIMEOUT', 30))
        }
        
        self.is_connected = False
        self.last_health_check = 0
        self.health_check_interval = 30  # seconds
        
    async def initialize(self):
        """Инициализация пула соединений с базой данных"""
        try:
            self.pool = await asyncpg.create_pool(**self.connection_params)
            self.is_connected = True
            logger.info("✅ Database connection pool initialized successfully")
            
            # Проверяем соединение
            await self.health_check()
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize database connection pool: {e}")
            self.is_connected = False
            raise
    
    async def close(self):
        """Закрытие пула соединений"""
        if self.pool:
            await self.pool.close()
            self.is_connected = False
            logger.info("🔒 Database connection pool closed")
    
    async def health_check(self) -> bool:
        """Проверка здоровья базы данных"""
        current_time = time.time()
        if current_time - self.last_health_check < self.health_check_interval:
            return self.is_connected
            
        try:
            if not self.pool:
                self.is_connected = False
                return False
                
            async with self.pool.acquire() as conn:
                await conn.fetchval('SELECT 1')
                self.is_connected = True
                self.last_health_check = current_time
                return True
                
        except Exception as e:
            logger.error(f"❌ Database health check failed: {e}")
            self.is_connected = False
            return False
    
    @asynccontextmanager
    async def get_connection(self):
        """Контекстный менеджер для получения соединения с БД"""
        if not self.pool:
            raise RuntimeError("Database pool not initialized")
            
        async with self.pool.acquire() as conn:
            yield conn
    
    async def execute_query(self, query: str, *args) -> List[Dict]:
        """Выполнение запроса с возвратом результатов"""
        try:
            async with self.get_connection() as conn:
                rows = await conn.fetch(query, *args)
                return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"❌ Query execution failed: {e}")
            logger.error(f"Query: {query}")
            logger.error(f"Args: {args}")
            raise
    
    async def execute_one(self, query: str, *args) -> Optional[Dict]:
        """Выполнение запроса с возвратом одного результата"""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow(query, *args)
                return dict(row) if row else None
        except Exception as e:
            logger.error(f"❌ Single query execution failed: {e}")
            logger.error(f"Query: {query}")
            logger.error(f"Args: {args}")
            raise
    
    async def execute_scalar(self, query: str, *args) -> Any:
        """Выполнение запроса с возвратом скалярного значения"""
        try:
            async with self.get_connection() as conn:
                return await conn.fetchval(query, *args)
        except Exception as e:
            logger.error(f"❌ Scalar query execution failed: {e}")
            logger.error(f"Query: {query}")
            logger.error(f"Args: {args}")
            raise
    
    async def execute_command(self, query: str, *args) -> str:
        """Выполнение команды (INSERT, UPDATE, DELETE)"""
        try:
            async with self.get_connection() as conn:
                return await conn.execute(query, *args)
        except Exception as e:
            logger.error(f"❌ Command execution failed: {e}")
            logger.error(f"Query: {query}")
            logger.error(f"Args: {args}")
            raise

class SolanaDataRepository:
    """Репозиторий для работы с данными Solana"""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
    
    async def save_network_stats(self, stats: Dict) -> str:
        """Сохранение статистики сети"""
        query = """
            INSERT INTO network_stats (current_slot, epoch, block_time_avg, tps, memory_pool_size, network_type)
            VALUES ($1, $2, $3, $4, $5, $6)
            RETURNING id
        """
        
        try:
            result = await self.db.execute_scalar(
                query,
                stats.get('current_slot', 0),
                stats.get('epoch', 0),
                stats.get('block_time_avg', 0.4),
                stats.get('tps', 0.0),
                stats.get('memory_pool_size', 0),
                stats.get('network_type', 'testnet')
            )
            logger.debug(f"✅ Network stats saved: {result}")
            return result
        except Exception as e:
            logger.error(f"❌ Failed to save network stats: {e}")
            raise
    
    async def save_validator_stats(self, stats: Dict) -> str:
        """Сохранение статистики валидаторов"""
        query = """
            INSERT INTO validator_stats (active_validators, delinquent_validators, total_validators, network_participation)
            VALUES ($1, $2, $3, $4)
            RETURNING id
        """
        
        try:
            result = await self.db.execute_scalar(
                query,
                stats.get('active_validators', 0),
                stats.get('delinquent_validators', 0),
                stats.get('total_validators', 0),
                stats.get('network_participation', 0.0)
            )
            logger.debug(f"✅ Validator stats saved: {result}")
            return result
        except Exception as e:
            logger.error(f"❌ Failed to save validator stats: {e}")
            raise
    
    async def save_supply_stats(self, stats: Dict) -> str:
        """Сохранение статистики supply"""
        query = """
            INSERT INTO supply_stats (total_supply, circulating_supply, non_circulating_supply, inflation_rate)
            VALUES ($1, $2, $3, $4)
            RETURNING id
        """
        
        try:
            result = await self.db.execute_scalar(
                query,
                stats.get('total_supply'),
                stats.get('circulating_supply'),
                stats.get('non_circulating_supply'),
                stats.get('inflation_rate')
            )
            logger.debug(f"✅ Supply stats saved: {result}")
            return result
        except Exception as e:
            logger.error(f"❌ Failed to save supply stats: {e}")
            raise
    
    async def save_network_health(self, health: Dict) -> str:
        """Сохранение метрик здоровья сети"""
        query = """
            INSERT INTO network_health (uptime, latency, error_rate, connection_status)
            VALUES ($1, $2, $3, $4)
            RETURNING id
        """
        
        try:
            result = await self.db.execute_scalar(
                query,
                health.get('uptime', 99.9),
                health.get('latency', 0.0),
                health.get('error_rate', 0.0),
                health.get('connection_status', 'healthy')
            )
            logger.debug(f"✅ Network health saved: {result}")
            return result
        except Exception as e:
            logger.error(f"❌ Failed to save network health: {e}")
            raise
    
    async def save_block(self, block: Dict) -> str:
        """Сохранение блока"""
        query = """
            INSERT INTO blocks (slot, timestamp, block_time, transaction_count, block_height, 
                              parent_slot, blockhash, epoch, leader, rewards, vote_transactions, failed_transactions)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
            ON CONFLICT (slot) DO UPDATE SET
                timestamp = EXCLUDED.timestamp,
                block_time = EXCLUDED.block_time,
                transaction_count = EXCLUDED.transaction_count,
                block_height = EXCLUDED.block_height,
                parent_slot = EXCLUDED.parent_slot,
                blockhash = EXCLUDED.blockhash,
                epoch = EXCLUDED.epoch,
                leader = EXCLUDED.leader,
                rewards = EXCLUDED.rewards,
                vote_transactions = EXCLUDED.vote_transactions,
                failed_transactions = EXCLUDED.failed_transactions
            RETURNING id
        """
        
        try:
            result = await self.db.execute_scalar(
                query,
                block.get('slot'),
                datetime.fromtimestamp(block.get('timestamp', time.time())),
                block.get('block_time', 0.4),
                block.get('transaction_count', 0),
                block.get('block_height'),
                block.get('parent_slot'),
                block.get('blockhash'),
                block.get('epoch', 0),
                block.get('leader', 'Unknown'),
                block.get('rewards', 0),
                block.get('vote_transactions', 0),
                block.get('failed_transactions', 0)
            )
            logger.debug(f"✅ Block saved: {result}")
            return result
        except Exception as e:
            logger.error(f"❌ Failed to save block: {e}")
            raise
    
    async def save_transactions(self, transactions: List[Dict], block_slot: int) -> List[str]:
        """Сохранение транзакций блока"""
        if not transactions:
            return []
        
        query = """
            INSERT INTO transactions (signature, block_slot, fee, success, instruction_count, 
                                    compute_units, priority_fee, transaction_type, status)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
            ON CONFLICT (signature) DO UPDATE SET
                block_slot = EXCLUDED.block_slot,
                fee = EXCLUDED.fee,
                success = EXCLUDED.success,
                instruction_count = EXCLUDED.instruction_count,
                compute_units = EXCLUDED.compute_units,
                priority_fee = EXCLUDED.priority_fee,
                transaction_type = EXCLUDED.transaction_type,
                status = EXCLUDED.status
            RETURNING id
        """
        
        saved_ids = []
        try:
            async with self.db.get_connection() as conn:
                for tx in transactions:
                    result = await conn.fetchval(
                        query,
                        tx.get('signature', f"tx_{block_slot}_{len(saved_ids)}"),
                        block_slot,
                        tx.get('fee', 5000),
                        tx.get('success', True),
                        tx.get('instruction_count', 1),
                        tx.get('compute_units', 1000),
                        tx.get('priority_fee', 0),
                        tx.get('type', 'unknown'),
                        tx.get('status', 'confirmed')
                    )
                    saved_ids.append(result)
            
            logger.debug(f"✅ {len(saved_ids)} transactions saved for block {block_slot}")
            return saved_ids
        except Exception as e:
            logger.error(f"❌ Failed to save transactions: {e}")
            raise
    
    async def save_memory_pool_transactions(self, transactions: List[Dict]) -> List[str]:
        """Сохранение транзакций memory pool"""
        if not transactions:
            return []
        
        # Сначала сохраняем транзакции
        tx_ids = []
        for tx in transactions:
            tx_query = """
                INSERT INTO transactions (signature, fee, success, instruction_count, 
                                        compute_units, priority_fee, transaction_type, status)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                ON CONFLICT (signature) DO UPDATE SET
                    fee = EXCLUDED.fee,
                    success = EXCLUDED.success,
                    instruction_count = EXCLUDED.instruction_count,
                    compute_units = EXCLUDED.compute_units,
                    priority_fee = EXCLUDED.priority_fee,
                    transaction_type = EXCLUDED.transaction_type,
                    status = EXCLUDED.status
                RETURNING id
            """
            
            try:
                tx_id = await self.db.execute_scalar(
                    tx_query,
                    tx.get('signature', f"mp_tx_{int(time.time())}_{len(tx_ids)}"),
                    tx.get('fee', 5000),
                    tx.get('success', True),
                    tx.get('instruction_count', 1),
                    tx.get('compute_units', 1000),
                    tx.get('priority_fee', 0),
                    tx.get('type', 'unknown'),
                    tx.get('status', 'pending')
                )
                tx_ids.append(tx_id)
            except Exception as e:
                logger.error(f"❌ Failed to save memory pool transaction: {e}")
                continue
        
        # Затем сохраняем в memory pool
        mp_ids = []
        for i, tx_id in enumerate(tx_ids):
            mp_query = """
                INSERT INTO memory_pool (transaction_id, status, priority_fee, compute_units)
                VALUES ($1, $2, $3, $4)
                ON CONFLICT (transaction_id) DO UPDATE SET
                    status = EXCLUDED.status,
                    priority_fee = EXCLUDED.priority_fee,
                    compute_units = EXCLUDED.compute_units
                RETURNING id
            """
            
            try:
                mp_id = await self.db.execute_scalar(
                    mp_query,
                    tx_id,
                    transactions[i].get('status', 'pending'),
                    transactions[i].get('priority_fee', 0),
                    transactions[i].get('compute_units', 1000)
                )
                mp_ids.append(mp_id)
            except Exception as e:
                logger.error(f"❌ Failed to save memory pool entry: {e}")
                continue
        
        logger.debug(f"✅ {len(mp_ids)} memory pool transactions saved")
        return mp_ids
    
    async def save_account_info(self, account: Dict) -> str:
        """Сохранение информации об аккаунте"""
        query = """
            INSERT INTO accounts (address, lamports, sol_balance, owner, executable, rent_epoch, data_size)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            ON CONFLICT (address) DO UPDATE SET
                lamports = EXCLUDED.lamports,
                sol_balance = EXCLUDED.sol_balance,
                owner = EXCLUDED.owner,
                executable = EXCLUDED.executable,
                rent_epoch = EXCLUDED.rent_epoch,
                data_size = EXCLUDED.data_size,
                last_updated = NOW()
            RETURNING id
        """
        
        try:
            result = await self.db.execute_scalar(
                query,
                account.get('address'),
                account.get('lamports', 0),
                account.get('sol_balance', 0.0),
                account.get('owner'),
                account.get('executable', False),
                account.get('rent_epoch'),
                account.get('data_size', 0)
            )
            logger.debug(f"✅ Account info saved: {result}")
            return result
        except Exception as e:
            logger.error(f"❌ Failed to save account info: {e}")
            raise
    
    async def get_dashboard_summary(self) -> Dict:
        """Получение сводки для дашборда"""
        try:
            result = await self.db.execute_scalar("SELECT get_dashboard_summary()")
            return json.loads(result) if result else {}
        except Exception as e:
            logger.error(f"❌ Failed to get dashboard summary: {e}")
            return {}
    
    async def get_historical_data(self, period_hours: int = 24) -> List[Dict]:
        """Получение исторических данных для графиков"""
        try:
            query = "SELECT * FROM get_historical_data($1)"
            return await self.db.execute_query(query, period_hours)
        except Exception as e:
            logger.error(f"❌ Failed to get historical data: {e}")
            return []
    
    async def get_recent_blocks(self, limit: int = 20) -> List[Dict]:
        """Получение последних блоков"""
        try:
            query = "SELECT * FROM get_recent_blocks($1)"
            return await self.db.execute_query(query, limit)
        except Exception as e:
            logger.error(f"❌ Failed to get recent blocks: {e}")
            return []
    
    async def get_memory_pool_summary(self) -> Dict:
        """Получение сводки memory pool"""
        try:
            result = await self.db.execute_scalar("SELECT get_memory_pool_summary()")
            return json.loads(result) if result else {}
        except Exception as e:
            logger.error(f"❌ Failed to get memory pool summary: {e}")
            return {}
    
    async def get_account_info(self, address: str) -> Optional[Dict]:
        """Получение информации об аккаунте"""
        try:
            query = "SELECT * FROM accounts WHERE address = $1"
            return await self.db.execute_one(query, address)
        except Exception as e:
            logger.error(f"❌ Failed to get account info: {e}")
            return None
    
    async def update_system_health(self, component: str, status: str, message: str, metrics: Dict = None):
        """Обновление статуса здоровья системы"""
        query = """
            INSERT INTO system_health (component, status, message, metrics)
            VALUES ($1, $2, $3, $4)
        """
        
        try:
            await self.db.execute_command(
                query,
                component,
                status,
                message,
                json.dumps(metrics) if metrics else None
            )
            logger.debug(f"✅ System health updated: {component} - {status}")
        except Exception as e:
            logger.error(f"❌ Failed to update system health: {e}")
    
    async def cleanup_old_data(self):
        """Очистка старых данных"""
        try:
            await self.db.execute_scalar("SELECT cleanup_old_data()")
            logger.info("✅ Old data cleanup completed")
        except Exception as e:
            logger.error(f"❌ Failed to cleanup old data: {e}")
    
    async def get_database_health(self) -> List[Dict]:
        """Получение статуса здоровья базы данных"""
        try:
            query = "SELECT * FROM monitor_database_health()"
            return await self.db.execute_query(query)
        except Exception as e:
            logger.error(f"❌ Failed to get database health: {e}")
            return []

# Глобальный экземпляр менеджера базы данных
db_manager = DatabaseManager()
data_repository = SolanaDataRepository(db_manager)

async def initialize_database():
    """Инициализация базы данных"""
    await db_manager.initialize()
    logger.info("🎯 Database system initialized successfully")

async def close_database():
    """Закрытие соединения с базой данных"""
    await db_manager.close()
    logger.info("🔒 Database system closed")
