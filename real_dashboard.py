"""
Real Solana Dashboard
Дашборд с реальными данными из Solana сети
"""

import asyncio
import json
import random
import math
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from contextlib import asynccontextmanager
import os
from dotenv import load_dotenv

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from loguru import logger

from simple_real_monitor import SimpleRealMonitor

# Загружаем переменные окружения
load_dotenv()

# Глобальный монитор
monitor = None
websocket_clients = []

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Управление жизненным циклом приложения"""
    global monitor
    
    # Запуск монитора
    monitor = SimpleRealMonitor(use_testnet=True)
    logger.info("🎯 Реальный дашборд Solana запущен")
    
    # Запуск задачи обновления данных
    asyncio.create_task(update_real_data())
    
    yield
    
    # Очистка при завершении
    logger.info("🛑 Остановка реального дашборда")

app = FastAPI(
    title="Real Solana Dashboard",
    description="Дашборд с реальными данными Solana",
    version="1.0.0",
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
    logger.info("WebSocket клиент подключен")
    
    try:
        while True:
            # Ждем сообщения от клиента
            data = await websocket.receive_text()
            logger.debug(f"Получено сообщение: {data}")
    except WebSocketDisconnect:
        websocket_clients.remove(websocket)
        logger.info("WebSocket клиент отключен")

async def update_real_data():
    """Обновление реальных данных и отправка через WebSocket"""
    while True:
        try:
            if monitor:
                # Обновляем данные
                await monitor.update_stats()
                
                # Получаем статистику
                stats = monitor.get_stats()
                
                # Отправляем данные всем подключенным клиентам
                if websocket_clients:
                    message = json.dumps({
                        "type": "stats_update",
                        "data": stats,
                        "timestamp": datetime.now().isoformat()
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
            logger.error(f"Ошибка обновления данных: {e}")
            await asyncio.sleep(5)

@app.get("/api/stats")
async def get_stats():
    """API для получения статистики"""
    if not monitor:
        return JSONResponse({"error": "Монитор не инициализирован"}, status_code=500)
    
    stats = monitor.get_stats()
    return JSONResponse(stats)

@app.get("/api/blocks")
async def get_blocks():
    """API для получения списка блоков"""
    if not monitor:
        return JSONResponse({"error": "Монитор не инициализирован"}, status_code=500)
    
    blocks = monitor.get_blocks()
    return JSONResponse({
        "blocks": blocks,
        "total": len(blocks),
        "generated_at": datetime.now().isoformat()
    })

@app.get("/api/block/{slot}")
async def get_block_details(slot: int):
    """API для получения деталей блока"""
    if not monitor:
        return JSONResponse({"error": "Монитор не инициализирован"}, status_code=500)
    
    block = monitor.get_block_details(slot)
    if not block:
        return JSONResponse({"error": "Block not found"}, status_code=404)
    
    return JSONResponse({
        "block": block,
        "generated_at": datetime.now().isoformat()
    })

@app.get("/api/memory-pool-detailed")
async def get_memory_pool_detailed():
    """API для получения детальной информации о memory pool"""
    if not monitor:
        return JSONResponse({"error": "Монитор не инициализирован"}, status_code=500)
    
    memory_pool_data = monitor.get_memory_pool_detailed()
    return JSONResponse({
        "memory_pool": memory_pool_data,
        "generated_at": datetime.now().isoformat()
    })

async def get_real_historical_data(period: str):
    """Получить реальные исторические данные из Solana"""
    if not monitor:
        return []
    
    try:
        # Для testnet исторические данные ограничены
        # Получаем реальные данные из последних блоков
        current_slot = await monitor.get_current_slot()
        historical_data = []
        
        # Получаем данные из последних 20 блоков для демонстрации
        for i in range(20):
            slot = current_slot - i
            if slot <= 0:
                continue
                
            block = await monitor.get_block_simple(slot)
            if block:
                # Используем реальные данные из блоков
                timestamp = block.get('timestamp', time.time() - i * 0.4) * 1000
                tps = block.get('transaction_count', 0) / 0.4  # Примерный TPS
                block_time = block.get('block_time', 0.4)
                
                historical_data.append({
                    'timestamp': timestamp,
                    'tps': round(tps, 2),
                    'block_time': round(block_time, 3)
                })
        
        return historical_data
        
    except Exception as e:
        logger.error(f"Ошибка получения исторических данных: {e}")
        return []

@app.get("/api/historical-data/{period}")
async def get_historical_data(period: str):
    """API для получения исторических данных"""
    valid_periods = ['1h', '1d', '1w', '1m', '1y']
    if period not in valid_periods:
        return JSONResponse({"error": "Invalid period"}, status_code=400)
    
    data = await get_real_historical_data(period)
    return JSONResponse({
        "period": period,
        "data": data,
        "generated_at": datetime.now().isoformat(),
        "note": "Real data from Solana blockchain"
    })

@app.get("/api/network-info")
async def get_network_info():
    """API для получения информации о сети"""
    if not monitor:
        return JSONResponse({"error": "Монитор не инициализирован"}, status_code=500)
    
    return JSONResponse({
        "network_type": monitor.network_type,
        "rpc_url": monitor.rpc_url,
        "current_slot": monitor.current_slot,
        "epoch": monitor.epoch,
        "status": "connected"
    })

@app.get("/api/validators")
async def get_validators():
    """API для получения информации о валидаторах"""
    if not monitor:
        return JSONResponse({"error": "Монитор не инициализирован"}, status_code=500)
    
    return JSONResponse({
        "validators": monitor.validator_info,
        "generated_at": datetime.now().isoformat()
    })

@app.get("/api/supply")
async def get_supply():
    """API для получения информации о supply SOL"""
    if not monitor:
        return JSONResponse({"error": "Монитор не инициализирован"}, status_code=500)
    
    return JSONResponse({
        "supply": monitor.supply_info,
        "generated_at": datetime.now().isoformat()
    })

@app.get("/api/account/{account_address}")
async def get_account(account_address: str):
    """API для получения информации об аккаунте"""
    if not monitor:
        return JSONResponse({"error": "Монитор не инициализирован"}, status_code=500)
    
    account_info = await monitor.get_account_info(account_address)
    if not account_info:
        return JSONResponse({"error": "Account not found"}, status_code=404)
    
    return JSONResponse({
        "account": account_info,
        "generated_at": datetime.now().isoformat()
    })

@app.get("/api/health")
async def get_network_health():
    """API для получения health метрик сети"""
    if not monitor:
        return JSONResponse({"error": "Монитор не инициализирован"}, status_code=500)
    
    return JSONResponse({
        "health": monitor.network_health,
        "generated_at": datetime.now().isoformat()
    })

if __name__ == "__main__":
    import uvicorn
    
    # Настройка логирования
    logger.add("logs/real_dashboard.log", rotation="1 day", retention="7 days")
    os.makedirs("logs", exist_ok=True)
    
    # Запуск сервера
    logger.info("🎯 Запуск реального дашборда Solana на 0.0.0.0:8081")
    uvicorn.run(
        "real_dashboard:app",
        host="0.0.0.0",
        port=8081,
        reload=False,
        log_level="info"
    )
