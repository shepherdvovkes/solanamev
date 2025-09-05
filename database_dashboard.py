"""
Database-powered Solana Dashboard
Dashboard that reads data from PostgreSQL database instead of direct blockchain queries
"""

import asyncio
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from contextlib import asynccontextmanager
import os
from dotenv import load_dotenv

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from loguru import logger

from database import data_repository, db_manager, initialize_database, close_database
from data_collector import collector_manager

# Загружаем переменные окружения
load_dotenv()

# Глобальные переменные
websocket_clients = []
dashboard_stats = {
    'total_requests': 0,
    'websocket_connections': 0,
    'last_data_update': None,
    'database_status': 'unknown'
}

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Управление жизненным циклом приложения"""
    # Инициализация
    logger.info("🚀 Starting database-powered Solana dashboard...")
    
    try:
        # Инициализируем базу данных
        await initialize_database()
        dashboard_stats['database_status'] = 'connected'
        
        # Запускаем сборщик данных
        await collector_manager.start_collector('main', use_testnet=True)
        
        # Запускаем задачу обновления данных
        asyncio.create_task(update_dashboard_data())
        
        # Запускаем задачу мониторинга системы
        asyncio.create_task(system_monitoring())
        
        logger.info("✅ Database dashboard initialized successfully")
        
        yield
        
    except Exception as e:
        logger.error(f"❌ Failed to initialize dashboard: {e}")
        dashboard_stats['database_status'] = 'error'
        raise
    
    finally:
        # Очистка при завершении
        logger.info("🛑 Stopping database dashboard...")
        
        # Останавливаем сборщик данных
        await collector_manager.stop_all_collectors()
        
        # Закрываем соединение с базой данных
        await close_database()
        
        dashboard_stats['database_status'] = 'disconnected'
        logger.info("✅ Database dashboard stopped")

app = FastAPI(
    title="Database-powered Solana Dashboard",
    description="Dashboard with real-time data from PostgreSQL database",
    version="2.0.0",
    lifespan=lifespan
)

# Настройка статических файлов и шаблонов
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    """Главная страница дашборда"""
    return templates.TemplateResponse("real_dashboard.html", {"request": request})

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint для real-time обновлений"""
    await websocket.accept()
    websocket_clients.append(websocket)
    dashboard_stats['websocket_connections'] = len(websocket_clients)
    logger.info(f"WebSocket клиент подключен (всего: {len(websocket_clients)})")
    
    try:
        while True:
            # Ждем сообщения от клиента
            data = await websocket.receive_text()
            logger.debug(f"Получено сообщение: {data}")
    except WebSocketDisconnect:
        websocket_clients.remove(websocket)
        dashboard_stats['websocket_connections'] = len(websocket_clients)
        logger.info(f"WebSocket клиент отключен (осталось: {len(websocket_clients)})")

async def update_dashboard_data():
    """Обновление данных дашборда и отправка через WebSocket"""
    while True:
        try:
            # Получаем сводку данных из базы
            summary = await data_repository.get_dashboard_summary()
            
            if summary:
                dashboard_stats['last_data_update'] = datetime.now()
                
                # Отправляем данные всем подключенным клиентам
                if websocket_clients:
                    message = json.dumps({
                        "type": "stats_update",
                        "data": summary,
                        "timestamp": datetime.now().isoformat(),
                        "dashboard_stats": dashboard_stats
                    })
                    
                    # Отправляем всем клиентам
                    disconnected_clients = []
                    for client in websocket_clients:
                        try:
                            await client.send_text(message)
                        except Exception as e:
                            logger.debug(f"Ошибка отправки WebSocket сообщения: {e}")
                            disconnected_clients.append(client)
                    
                    # Удаляем отключенных клиентов
                    for client in disconnected_clients:
                        if client in websocket_clients:
                            websocket_clients.remove(client)
                            logger.debug("WebSocket клиент удален из списка")
            
            await asyncio.sleep(2)  # Обновляем каждые 2 секунды
            
        except Exception as e:
            logger.error(f"Ошибка обновления данных дашборда: {e}")
            await asyncio.sleep(5)

async def system_monitoring():
    """Мониторинг системы"""
    while True:
        try:
            # Проверяем здоровье базы данных
            db_health = await db_manager.health_check()
            dashboard_stats['database_status'] = 'connected' if db_health else 'disconnected'
            
            # Обновляем статус системы в базе данных
            await data_repository.update_system_health(
                'dashboard', 
                'healthy' if db_health else 'error',
                f"Dashboard running, DB: {'connected' if db_health else 'disconnected'}"
            )
            
            await asyncio.sleep(30)  # Проверяем каждые 30 секунд
            
        except Exception as e:
            logger.error(f"Ошибка мониторинга системы: {e}")
            await asyncio.sleep(60)

@app.get("/api/stats")
async def get_stats():
    """API для получения статистики из базы данных"""
    try:
        dashboard_stats['total_requests'] += 1
        
        summary = await data_repository.get_dashboard_summary()
        if not summary:
            raise HTTPException(status_code=503, detail="No data available")
        
        return JSONResponse({
            **summary,
            "dashboard_stats": dashboard_stats
        })
    except Exception as e:
        logger.error(f"Ошибка получения статистики: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/blocks")
async def get_blocks():
    """API для получения списка блоков из базы данных"""
    try:
        dashboard_stats['total_requests'] += 1
        
        blocks = await data_repository.get_recent_blocks(limit=20)
        return JSONResponse({
            "blocks": blocks,
            "total": len(blocks),
            "generated_at": datetime.now().isoformat(),
            "source": "database"
        })
    except Exception as e:
        logger.error(f"Ошибка получения блоков: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/block/{slot}")
async def get_block_details(slot: int):
    """API для получения деталей блока из базы данных"""
    try:
        dashboard_stats['total_requests'] += 1
        
        # Получаем блок из базы данных
        query = """
            SELECT b.*, 
                   COALESCE(
                       json_agg(
                           json_build_object(
                               'signature', t.signature,
                               'fee', t.fee,
                               'success', t.success,
                               'type', t.transaction_type,
                               'compute_units', t.compute_units
                           )
                       ) FILTER (WHERE t.id IS NOT NULL), 
                       '[]'::json
                   ) as transactions
            FROM blocks b
            LEFT JOIN transactions t ON b.slot = t.block_slot
            WHERE b.slot = $1
            GROUP BY b.id
        """
        
        block_data = await data_repository.db.execute_one(query, slot)
        if not block_data:
            raise HTTPException(status_code=404, detail="Block not found")
        
        return JSONResponse({
            "block": block_data,
            "generated_at": datetime.now().isoformat(),
            "source": "database"
        })
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка получения деталей блока {slot}: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/memory-pool-detailed")
async def get_memory_pool_detailed():
    """API для получения детальной информации о memory pool из базы данных"""
    try:
        dashboard_stats['total_requests'] += 1
        
        memory_pool_data = await data_repository.get_memory_pool_summary()
        
        # Получаем детальные данные о транзакциях
        query = """
            SELECT t.*, mp.status as pool_status, mp.priority_fee, mp.compute_units
            FROM memory_pool mp
            JOIN transactions t ON mp.transaction_id = t.id
            WHERE mp.status = 'pending'
            ORDER BY mp.added_at DESC
            LIMIT 50
        """
        
        transactions = await data_repository.db.execute_query(query)
        
        return JSONResponse({
            "memory_pool": {
                **memory_pool_data,
                "transactions": transactions
            },
            "generated_at": datetime.now().isoformat(),
            "source": "database"
        })
    except Exception as e:
        logger.error(f"Ошибка получения memory pool: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/historical-data/{period}")
async def get_historical_data(period: str):
    """API для получения исторических данных из базы данных"""
    try:
        dashboard_stats['total_requests'] += 1
        
        valid_periods = {'1h': 1, '1d': 24, '1w': 168, '1m': 720, '1y': 8760}
        if period not in valid_periods:
            raise HTTPException(status_code=400, detail="Invalid period")
        
        hours = valid_periods[period]
        data = await data_repository.get_historical_data(hours)
        
        # Преобразуем данные для графиков
        chart_data = []
        for row in data:
            chart_data.append({
                'timestamp': row['timestamp'].timestamp() * 1000,  # JavaScript timestamp
                'tps': float(row['tps']),
                'block_time': float(row['block_time'])
            })
        
        return JSONResponse({
            "period": period,
            "data": chart_data,
            "generated_at": datetime.now().isoformat(),
            "source": "database"
        })
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка получения исторических данных: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/network-info")
async def get_network_info():
    """API для получения информации о сети из базы данных"""
    try:
        dashboard_stats['total_requests'] += 1
        
        # Получаем последние данные о сети
        query = """
            SELECT ns.*, vs.active_validators, vs.total_validators
            FROM network_stats ns
            LEFT JOIN validator_stats vs ON DATE_TRUNC('minute', ns.timestamp) = DATE_TRUNC('minute', vs.timestamp)
            ORDER BY ns.timestamp DESC
            LIMIT 1
        """
        
        network_data = await data_repository.db.execute_one(query)
        if not network_data:
            raise HTTPException(status_code=503, detail="No network data available")
        
        return JSONResponse({
            "network_type": network_data.get('network_type', 'testnet'),
            "current_slot": network_data.get('current_slot', 0),
            "epoch": network_data.get('epoch', 0),
            "active_validators": network_data.get('active_validators', 0),
            "total_validators": network_data.get('total_validators', 0),
            "status": dashboard_stats['database_status'],
            "last_update": network_data.get('timestamp', datetime.now()).isoformat(),
            "source": "database"
        })
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка получения информации о сети: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/validators")
async def get_validators():
    """API для получения информации о валидаторах из базы данных"""
    try:
        dashboard_stats['total_requests'] += 1
        
        # Получаем последние данные о валидаторах
        query = """
            SELECT * FROM validator_stats
            ORDER BY timestamp DESC
            LIMIT 1
        """
        
        validator_data = await data_repository.db.execute_one(query)
        if not validator_data:
            raise HTTPException(status_code=503, detail="No validator data available")
        
        return JSONResponse({
            "validators": validator_data,
            "generated_at": datetime.now().isoformat(),
            "source": "database"
        })
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка получения информации о валидаторах: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/supply")
async def get_supply():
    """API для получения информации о supply SOL из базы данных"""
    try:
        dashboard_stats['total_requests'] += 1
        
        # Получаем последние данные о supply
        query = """
            SELECT * FROM supply_stats
            ORDER BY timestamp DESC
            LIMIT 1
        """
        
        supply_data = await data_repository.db.execute_one(query)
        if not supply_data:
            raise HTTPException(status_code=503, detail="No supply data available")
        
        return JSONResponse({
            "supply": supply_data,
            "generated_at": datetime.now().isoformat(),
            "source": "database"
        })
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка получения информации о supply: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/account/{account_address}")
async def get_account(account_address: str):
    """API для получения информации об аккаунте из базы данных"""
    try:
        dashboard_stats['total_requests'] += 1
        
        # Сначала проверяем в базе данных
        account_info = await data_repository.get_account_info(account_address)
        
        if not account_info:
            # Если нет в базе, пытаемся получить через монитор и сохранить
            collector = collector_manager.get_collector('main')
            if collector:
                account_info = await collector.collect_account_info(account_address)
        
        if not account_info:
            raise HTTPException(status_code=404, detail="Account not found")
        
        return JSONResponse({
            "account": account_info,
            "generated_at": datetime.now().isoformat(),
            "source": "database"
        })
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка получения информации об аккаунте {account_address}: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/health")
async def get_network_health():
    """API для получения health метрик сети из базы данных"""
    try:
        dashboard_stats['total_requests'] += 1
        
        # Получаем последние данные о здоровье сети
        query = """
            SELECT * FROM network_health
            ORDER BY timestamp DESC
            LIMIT 1
        """
        
        health_data = await data_repository.db.execute_one(query)
        if not health_data:
            raise HTTPException(status_code=503, detail="No health data available")
        
        return JSONResponse({
            "health": health_data,
            "generated_at": datetime.now().isoformat(),
            "source": "database"
        })
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка получения health метрик: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/system/status")
async def get_system_status():
    """API для получения статуса системы"""
    try:
        # Получаем статистику сборщика данных
        collector_stats = collector_manager.get_all_collectors_stats()
        
        # Получаем здоровье базы данных
        db_health = await data_repository.get_database_health()
        
        return JSONResponse({
            "dashboard": dashboard_stats,
            "collectors": collector_stats,
            "database": {
                "status": dashboard_stats['database_status'],
                "health": db_health
            },
            "generated_at": datetime.now().isoformat()
        })
    except Exception as e:
        logger.error(f"Ошибка получения статуса системы: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/system/cleanup")
async def cleanup_old_data():
    """API для очистки старых данных"""
    try:
        await data_repository.cleanup_old_data()
        return JSONResponse({
            "message": "Old data cleanup completed",
            "timestamp": datetime.now().isoformat()
        })
    except Exception as e:
        logger.error(f"Ошибка очистки данных: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    
    # Настройка логирования
    logger.add("logs/database_dashboard.log", rotation="1 day", retention="7 days")
    os.makedirs("logs", exist_ok=True)
    
    # Запуск сервера
    logger.info("🎯 Запуск database-powered дашборда Solana на 0.0.0.0:8082")
    uvicorn.run(
        "database_dashboard:app",
        host="0.0.0.0",
        port=8082,
        reload=False,
        log_level="info"
    )
