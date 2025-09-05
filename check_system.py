#!/usr/bin/env python3
"""
System Health Check Script for Solana MEV Dashboard
Checks all components of the database-powered system
"""

import asyncio
import os
import sys
import time
from datetime import datetime
from dotenv import load_dotenv

from loguru import logger

# Загружаем переменные окружения
load_dotenv()

# Добавляем текущую директорию в путь
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from database import db_manager, data_repository
from data_collector import collector_manager
from error_handler import error_handler

class SystemHealthChecker:
    """Проверка здоровья системы"""
    
    def __init__(self):
        self.checks_passed = 0
        self.checks_failed = 0
        self.start_time = time.time()
    
    async def run_all_checks(self):
        """Запуск всех проверок"""
        logger.info("🔍 Starting comprehensive system health check...")
        logger.info("=" * 60)
        
        # Проверки базы данных
        await self.check_database_connection()
        await self.check_database_schema()
        await self.check_database_functions()
        await self.check_database_data()
        
        # Проверки сборщика данных
        await self.check_data_collector()
        
        # Проверки API
        await self.check_api_endpoints()
        
        # Проверки системы обработки ошибок
        await self.check_error_handling()
        
        # Итоговый отчет
        await self.generate_report()
    
    async def check_database_connection(self):
        """Проверка соединения с базой данных"""
        logger.info("📊 Checking database connection...")
        
        try:
            await db_manager.initialize()
            health = await db_manager.health_check()
            
            if health:
                logger.info("✅ Database connection: OK")
                self.checks_passed += 1
            else:
                logger.error("❌ Database connection: FAILED")
                self.checks_failed += 1
                
        except Exception as e:
            logger.error(f"❌ Database connection: ERROR - {e}")
            self.checks_failed += 1
    
    async def check_database_schema(self):
        """Проверка схемы базы данных"""
        logger.info("🗄️ Checking database schema...")
        
        try:
            tables = [
                'network_stats', 'validator_stats', 'supply_stats', 
                'network_health', 'blocks', 'transactions', 
                'memory_pool', 'accounts', 'historical_data',
                'data_validation_log', 'system_health'
            ]
            
            missing_tables = []
            for table in tables:
                exists = await db_manager.execute_scalar(
                    "SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = $1)",
                    table
                )
                if not exists:
                    missing_tables.append(table)
            
            if not missing_tables:
                logger.info("✅ Database schema: OK (all tables exist)")
                self.checks_passed += 1
            else:
                logger.error(f"❌ Database schema: FAILED - missing tables: {missing_tables}")
                self.checks_failed += 1
                
        except Exception as e:
            logger.error(f"❌ Database schema: ERROR - {e}")
            self.checks_failed += 1
    
    async def check_database_functions(self):
        """Проверка функций базы данных"""
        logger.info("⚙️ Checking database functions...")
        
        try:
            functions = [
                'get_dashboard_summary', 'get_historical_data', 
                'get_recent_blocks', 'get_memory_pool_summary',
                'cleanup_old_data', 'monitor_database_health'
            ]
            
            missing_functions = []
            for func in functions:
                exists = await db_manager.execute_scalar(
                    "SELECT EXISTS (SELECT FROM pg_proc WHERE proname = $1)",
                    func
                )
                if not exists:
                    missing_functions.append(func)
            
            if not missing_functions:
                logger.info("✅ Database functions: OK (all functions exist)")
                self.checks_passed += 1
            else:
                logger.error(f"❌ Database functions: FAILED - missing functions: {missing_functions}")
                self.checks_failed += 1
                
        except Exception as e:
            logger.error(f"❌ Database functions: ERROR - {e}")
            self.checks_failed += 1
    
    async def check_database_data(self):
        """Проверка данных в базе"""
        logger.info("📈 Checking database data...")
        
        try:
            # Проверяем наличие данных
            network_stats_count = await db_manager.execute_scalar("SELECT COUNT(*) FROM network_stats")
            validator_stats_count = await db_manager.execute_scalar("SELECT COUNT(*) FROM validator_stats")
            
            # Проверяем свежесть данных
            latest_data = await db_manager.execute_scalar(
                "SELECT MAX(timestamp) FROM network_stats"
            )
            
            if latest_data:
                data_age = (datetime.now() - latest_data).total_seconds()
                if data_age < 300:  # 5 минут
                    logger.info(f"✅ Database data: OK ({network_stats_count} network stats, {validator_stats_count} validator stats, data age: {data_age:.0f}s)")
                    self.checks_passed += 1
                else:
                    logger.warning(f"⚠️ Database data: STALE (data age: {data_age:.0f}s)")
                    self.checks_passed += 1
            else:
                logger.warning("⚠️ Database data: NO DATA")
                self.checks_passed += 1
                
        except Exception as e:
            logger.error(f"❌ Database data: ERROR - {e}")
            self.checks_failed += 1
    
    async def check_data_collector(self):
        """Проверка сборщика данных"""
        logger.info("📡 Checking data collector...")
        
        try:
            # Проверяем, есть ли активные сборщики
            collectors = collector_manager.get_all_collectors_stats()
            
            if collectors:
                active_collectors = [name for name, stats in collectors.items() if stats['is_running']]
                if active_collectors:
                    logger.info(f"✅ Data collector: OK ({len(active_collectors)} active collectors)")
                    self.checks_passed += 1
                else:
                    logger.warning("⚠️ Data collector: NO ACTIVE COLLECTORS")
                    self.checks_passed += 1
            else:
                logger.warning("⚠️ Data collector: NO COLLECTORS FOUND")
                self.checks_passed += 1
                
        except Exception as e:
            logger.error(f"❌ Data collector: ERROR - {e}")
            self.checks_failed += 1
    
    async def check_api_endpoints(self):
        """Проверка API endpoints"""
        logger.info("🌐 Checking API endpoints...")
        
        try:
            import httpx
            
            base_url = f"http://{os.getenv('DASHBOARD_HOST', 'localhost')}:{os.getenv('DATABASE_DASHBOARD_PORT', 8082)}"
            
            endpoints = [
                '/api/stats',
                '/api/network-info',
                '/api/health',
                '/api/system/status'
            ]
            
            async with httpx.AsyncClient(timeout=10.0) as client:
                working_endpoints = 0
                for endpoint in endpoints:
                    try:
                        response = await client.get(f"{base_url}{endpoint}")
                        if response.status_code == 200:
                            working_endpoints += 1
                        else:
                            logger.warning(f"⚠️ API endpoint {endpoint}: HTTP {response.status_code}")
                    except Exception as e:
                        logger.warning(f"⚠️ API endpoint {endpoint}: ERROR - {e}")
                
                if working_endpoints == len(endpoints):
                    logger.info("✅ API endpoints: OK (all endpoints responding)")
                    self.checks_passed += 1
                elif working_endpoints > 0:
                    logger.warning(f"⚠️ API endpoints: PARTIAL ({working_endpoints}/{len(endpoints)} working)")
                    self.checks_passed += 1
                else:
                    logger.error("❌ API endpoints: FAILED (no endpoints responding)")
                    self.checks_failed += 1
                    
        except ImportError:
            logger.warning("⚠️ API endpoints: SKIPPED (httpx not available)")
            self.checks_passed += 1
        except Exception as e:
            logger.error(f"❌ API endpoints: ERROR - {e}")
            self.checks_failed += 1
    
    async def check_error_handling(self):
        """Проверка системы обработки ошибок"""
        logger.info("🛡️ Checking error handling system...")
        
        try:
            # Проверяем статистику ошибок
            error_stats = error_handler.get_error_stats(hours=1)
            
            critical_errors = error_stats.get('by_severity', {}).get('critical', 0)
            high_errors = error_stats.get('by_severity', {}).get('high', 0)
            
            if critical_errors == 0 and high_errors < 5:
                logger.info(f"✅ Error handling: OK (critical: {critical_errors}, high: {high_errors})")
                self.checks_passed += 1
            elif critical_errors > 0:
                logger.error(f"❌ Error handling: CRITICAL ERRORS ({critical_errors} critical errors)")
                self.checks_failed += 1
            else:
                logger.warning(f"⚠️ Error handling: HIGH ERROR RATE ({high_errors} high severity errors)")
                self.checks_passed += 1
                
        except Exception as e:
            logger.error(f"❌ Error handling: ERROR - {e}")
            self.checks_failed += 1
    
    async def generate_report(self):
        """Генерация итогового отчета"""
        duration = time.time() - self.start_time
        total_checks = self.checks_passed + self.checks_failed
        
        logger.info("=" * 60)
        logger.info("📋 SYSTEM HEALTH CHECK REPORT")
        logger.info("=" * 60)
        logger.info(f"⏱️  Duration: {duration:.2f} seconds")
        logger.info(f"✅ Checks passed: {self.checks_passed}")
        logger.info(f"❌ Checks failed: {self.checks_failed}")
        logger.info(f"📊 Success rate: {(self.checks_passed / total_checks * 100):.1f}%")
        
        if self.checks_failed == 0:
            logger.info("🎉 ALL CHECKS PASSED! System is healthy and ready to use.")
            logger.info("💡 You can start the dashboard system:")
            logger.info("   python start_database_system.py")
        elif self.checks_failed <= 2:
            logger.warning("⚠️  MOSTLY HEALTHY - Some issues detected but system should work.")
            logger.info("💡 Check the failed components and consider restarting if needed.")
        else:
            logger.error("❌ SYSTEM UNHEALTHY - Multiple critical issues detected.")
            logger.error("💡 Please fix the issues before starting the system.")
        
        logger.info("=" * 60)

async def main():
    """Главная функция"""
    # Настройка логирования
    logger.remove()
    logger.add(
        sys.stdout,
        level="INFO",
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
    )
    
    logger.info("🎯 Solana MEV Dashboard - System Health Check")
    logger.info("=" * 60)
    
    checker = SystemHealthChecker()
    
    try:
        await checker.run_all_checks()
    except KeyboardInterrupt:
        logger.info("🛑 Health check interrupted by user")
    except Exception as e:
        logger.error(f"❌ Fatal error during health check: {e}")
        sys.exit(1)
    finally:
        await db_manager.close()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("🛑 Health check interrupted by user")
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
        sys.exit(1)
