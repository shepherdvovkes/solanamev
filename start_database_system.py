#!/usr/bin/env python3
"""
Start Database-Powered Solana MEV Dashboard System
Launches the complete system with database, data collection, and dashboard
"""

import asyncio
import os
import sys
import signal
from datetime import datetime
from dotenv import load_dotenv

from loguru import logger

# Загружаем переменные окружения
load_dotenv()

# Добавляем текущую директорию в путь
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from database import initialize_database, close_database
from data_collector import start_data_collection, stop_data_collection
from error_handler import start_error_handling, stop_error_handling
from database_dashboard import app
import uvicorn

class SolanaSystemManager:
    """Менеджер системы Solana Dashboard"""
    
    def __init__(self):
        self.is_running = False
        self.tasks = []
        self.server = None
        
    async def start_system(self):
        """Запуск всей системы"""
        if self.is_running:
            logger.warning("⚠️ System is already running")
            return
        
        logger.info("🚀 Starting Solana Database-Powered Dashboard System...")
        
        try:
            # 1. Инициализируем базу данных
            logger.info("📊 Initializing database...")
            await initialize_database()
            
            # 2. Запускаем систему обработки ошибок
            logger.info("🛡️ Starting error handling system...")
            error_task = asyncio.create_task(start_error_handling())
            self.tasks.append(error_task)
            
            # 3. Запускаем сбор данных
            logger.info("📡 Starting data collection...")
            await start_data_collection(use_testnet=True)
            
            # 4. Запускаем dashboard сервер
            logger.info("🌐 Starting dashboard server...")
            config = uvicorn.Config(
                app,
                host=os.getenv('DASHBOARD_HOST', '0.0.0.0'),
                port=int(os.getenv('DATABASE_DASHBOARD_PORT', 8082)),
                log_level=os.getenv('LOG_LEVEL', 'info').lower(),
                access_log=True
            )
            self.server = uvicorn.Server(config)
            server_task = asyncio.create_task(self.server.serve())
            self.tasks.append(server_task)
            
            self.is_running = True
            logger.info("✅ Solana Database-Powered Dashboard System started successfully!")
            logger.info(f"🌐 Dashboard available at: http://{os.getenv('DASHBOARD_HOST', '0.0.0.0')}:{os.getenv('DATABASE_DASHBOARD_PORT', 8082)}")
            logger.info(f"📊 Database: {os.getenv('DB_HOST', 'localhost')}:{os.getenv('DB_PORT', 5432)}")
            logger.info(f"🔍 PgAdmin: http://localhost:8080 (admin@solana-dashboard.com / admin_password_2024)")
            
            # Ждем завершения всех задач
            await asyncio.gather(*self.tasks, return_exceptions=True)
            
        except Exception as e:
            logger.error(f"❌ Failed to start system: {e}")
            await self.stop_system()
            raise
    
    async def stop_system(self):
        """Остановка всей системы"""
        if not self.is_running:
            return
        
        logger.info("🛑 Stopping Solana Database-Powered Dashboard System...")
        
        try:
            # Останавливаем сервер
            if self.server:
                self.server.should_exit = True
            
            # Отменяем все задачи
            for task in self.tasks:
                if not task.done():
                    task.cancel()
            
            # Ждем завершения задач
            if self.tasks:
                await asyncio.gather(*self.tasks, return_exceptions=True)
            
            # Останавливаем сбор данных
            logger.info("📡 Stopping data collection...")
            await stop_data_collection()
            
            # Останавливаем систему обработки ошибок
            logger.info("🛡️ Stopping error handling system...")
            await stop_error_handling()
            
            # Закрываем базу данных
            logger.info("📊 Closing database connections...")
            await close_database()
            
            self.is_running = False
            logger.info("✅ System stopped successfully")
            
        except Exception as e:
            logger.error(f"❌ Error stopping system: {e}")

# Глобальный менеджер системы
system_manager = SolanaSystemManager()

def signal_handler(signum, frame):
    """Обработчик сигналов для graceful shutdown"""
    logger.info(f"Received signal {signum}, shutting down gracefully...")
    asyncio.create_task(system_manager.stop_system())

async def main():
    """Главная функция"""
    # Настройка логирования
    log_level = os.getenv('LOG_LEVEL', 'INFO')
    logger.remove()  # Удаляем стандартный обработчик
    
    # Добавляем консольный вывод
    logger.add(
        sys.stdout,
        level=log_level,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
    )
    
    # Добавляем файловый вывод
    os.makedirs("logs", exist_ok=True)
    logger.add(
        "logs/system.log",
        level=log_level,
        rotation="1 day",
        retention="7 days",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}"
    )
    
    # Настройка обработчиков сигналов
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    try:
        # Запускаем систему
        await system_manager.start_system()
    except KeyboardInterrupt:
        logger.info("🛑 Received keyboard interrupt")
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
    finally:
        # Останавливаем систему
        await system_manager.stop_system()

if __name__ == "__main__":
    # Проверяем наличие .env файла
    if not os.path.exists('.env'):
        logger.warning("⚠️ .env file not found, using default values")
        logger.info("💡 Copy env.example to .env and configure your settings")
    
    # Запускаем систему
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("🛑 System interrupted by user")
    except Exception as e:
        logger.error(f"❌ System failed to start: {e}")
        sys.exit(1)
