#!/usr/bin/env python3
"""
Database Initialization Script for Solana MEV Dashboard
Creates database schema and initializes data
"""

import asyncio
import os
import sys
from dotenv import load_dotenv

from loguru import logger

# Загружаем переменные окружения
load_dotenv()

# Добавляем текущую директорию в путь
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from database import db_manager, data_repository

async def init_database():
    """Инициализация базы данных"""
    logger.info("🚀 Starting database initialization...")
    
    try:
        # Инициализируем соединение с базой данных
        await db_manager.initialize()
        logger.info("✅ Database connection established")
        
        # Проверяем, существует ли схема
        schema_exists = await db_manager.execute_scalar(
            "SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = 'network_stats')"
        )
        
        if schema_exists:
            logger.info("📊 Database schema already exists")
            
            # Проверяем, есть ли данные
            data_count = await db_manager.execute_scalar("SELECT COUNT(*) FROM network_stats")
            logger.info(f"📈 Found {data_count} records in network_stats table")
            
            if data_count == 0:
                logger.info("💾 No data found, initializing with sample data...")
                await initialize_sample_data()
            else:
                logger.info("✅ Database already contains data")
        else:
            logger.warning("⚠️ Database schema not found!")
            logger.info("💡 Please run the database schema creation first:")
            logger.info("   docker-compose -f docker-compose.database.yml up -d")
            logger.info("   The schema will be created automatically from database_schema.sql")
            return False
        
        # Проверяем функции базы данных
        await check_database_functions()
        
        # Проверяем индексы
        await check_database_indexes()
        
        # Проверяем представления
        await check_database_views()
        
        logger.info("✅ Database initialization completed successfully!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Database initialization failed: {e}")
        return False
    finally:
        await db_manager.close()

async def initialize_sample_data():
    """Инициализация с примерными данными"""
    try:
        # Добавляем начальные данные о системе
        await data_repository.update_system_health(
            'database', 'healthy', 'Database initialized with sample data'
        )
        
        # Добавляем примерные данные о сети
        sample_network_stats = {
            'current_slot': 1000000,
            'epoch': 100,
            'block_time_avg': 0.4,
            'tps': 2500.0,
            'memory_pool_size': 150,
            'network_type': 'testnet'
        }
        
        await data_repository.save_network_stats(sample_network_stats)
        
        # Добавляем примерные данные о валидаторах
        sample_validator_stats = {
            'active_validators': 1500,
            'delinquent_validators': 50,
            'total_validators': 1550,
            'network_participation': 96.8
        }
        
        await data_repository.save_validator_stats(sample_validator_stats)
        
        # Добавляем примерные данные о supply
        sample_supply_stats = {
            'total_supply': 500000000.0,
            'circulating_supply': 450000000.0,
            'non_circulating_supply': 50000000.0,
            'inflation_rate': 6.5
        }
        
        await data_repository.save_supply_stats(sample_supply_stats)
        
        # Добавляем примерные данные о здоровье сети
        sample_network_health = {
            'uptime': 99.9,
            'latency': 45.2,
            'error_rate': 0.1,
            'connection_status': 'healthy'
        }
        
        await data_repository.save_network_health(sample_network_health)
        
        logger.info("✅ Sample data initialized successfully")
        
    except Exception as e:
        logger.error(f"❌ Failed to initialize sample data: {e}")

async def check_database_functions():
    """Проверка функций базы данных"""
    try:
        functions = [
            'get_dashboard_summary',
            'get_historical_data',
            'get_recent_blocks',
            'get_memory_pool_summary',
            'cleanup_old_data',
            'monitor_database_health'
        ]
        
        for func_name in functions:
            exists = await db_manager.execute_scalar(
                "SELECT EXISTS (SELECT FROM pg_proc WHERE proname = $1)",
                func_name
            )
            
            if exists:
                logger.info(f"✅ Function {func_name} exists")
            else:
                logger.warning(f"⚠️ Function {func_name} not found")
        
    except Exception as e:
        logger.error(f"❌ Error checking database functions: {e}")

async def check_database_indexes():
    """Проверка индексов базы данных"""
    try:
        indexes = [
            'idx_network_stats_timestamp',
            'idx_network_stats_slot',
            'idx_validator_stats_timestamp',
            'idx_blocks_slot',
            'idx_transactions_signature',
            'idx_memory_pool_status'
        ]
        
        for index_name in indexes:
            exists = await db_manager.execute_scalar(
                "SELECT EXISTS (SELECT FROM pg_indexes WHERE indexname = $1)",
                index_name
            )
            
            if exists:
                logger.info(f"✅ Index {index_name} exists")
            else:
                logger.warning(f"⚠️ Index {index_name} not found")
        
    except Exception as e:
        logger.error(f"❌ Error checking database indexes: {e}")

async def check_database_views():
    """Проверка представлений базы данных"""
    try:
        views = [
            'latest_network_stats',
            'latest_validator_stats',
            'latest_supply_stats',
            'latest_network_health',
            'recent_blocks',
            'recent_transactions',
            'memory_pool_summary',
            'dashboard_realtime'
        ]
        
        for view_name in views:
            exists = await db_manager.execute_scalar(
                "SELECT EXISTS (SELECT FROM information_schema.views WHERE table_name = $1)",
                view_name
            )
            
            if exists:
                logger.info(f"✅ View {view_name} exists")
            else:
                logger.warning(f"⚠️ View {view_name} not found")
        
    except Exception as e:
        logger.error(f"❌ Error checking database views: {e}")

async def test_database_operations():
    """Тестирование операций с базой данных"""
    try:
        logger.info("🧪 Testing database operations...")
        
        # Тестируем получение сводки
        summary = await data_repository.get_dashboard_summary()
        if summary:
            logger.info("✅ Dashboard summary query works")
        else:
            logger.warning("⚠️ Dashboard summary query returned empty result")
        
        # Тестируем получение исторических данных
        historical_data = await data_repository.get_historical_data(1)
        logger.info(f"✅ Historical data query works (returned {len(historical_data)} records)")
        
        # Тестируем получение последних блоков
        recent_blocks = await data_repository.get_recent_blocks(5)
        logger.info(f"✅ Recent blocks query works (returned {len(recent_blocks)} records)")
        
        # Тестируем получение сводки memory pool
        memory_pool_summary = await data_repository.get_memory_pool_summary()
        if memory_pool_summary:
            logger.info("✅ Memory pool summary query works")
        else:
            logger.warning("⚠️ Memory pool summary query returned empty result")
        
        # Тестируем health check
        db_health = await data_repository.get_database_health()
        logger.info(f"✅ Database health check works (returned {len(db_health)} metrics)")
        
        logger.info("✅ All database operations tested successfully")
        
    except Exception as e:
        logger.error(f"❌ Error testing database operations: {e}")

async def main():
    """Главная функция"""
    # Настройка логирования
    logger.remove()
    logger.add(
        sys.stdout,
        level="INFO",
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
    )
    
    logger.info("🎯 Solana MEV Dashboard - Database Initialization")
    logger.info("=" * 60)
    
    # Инициализируем базу данных
    success = await init_database()
    
    if success:
        # Тестируем операции
        await test_database_operations()
        
        logger.info("=" * 60)
        logger.info("🎉 Database initialization completed successfully!")
        logger.info("💡 You can now start the dashboard system:")
        logger.info("   python start_database_system.py")
    else:
        logger.error("=" * 60)
        logger.error("❌ Database initialization failed!")
        logger.error("💡 Please check the database connection and try again")
        sys.exit(1)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("🛑 Initialization interrupted by user")
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
        sys.exit(1)
