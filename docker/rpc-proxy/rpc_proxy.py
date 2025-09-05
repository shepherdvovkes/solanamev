"""
RPC Proxy с кэшированием для Solana
"""

import asyncio
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import os
from dotenv import load_dotenv

import httpx
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
import uvicorn
from loguru import logger
import redis.asyncio as redis

# Загружаем переменные окружения
load_dotenv()

app = FastAPI(title="Solana RPC Proxy", version="1.0.0")

# Настройки
RPC_URL = os.getenv('SOLANA_RPC_URL', 'https://api.mainnet-beta.solana.com')
REDIS_URL = os.getenv('REDIS_URL', 'redis://redis:6379')
CACHE_TTL = int(os.getenv('CACHE_TTL', 30))  # секунды

# HTTP клиент
client = httpx.AsyncClient(timeout=30.0)
redis_client = None

# Методы, которые кэшируются
CACHEABLE_METHODS = {
    'getSlot': 5,  # 5 секунд
    'getEpochInfo': 10,  # 10 секунд
    'getBlockHeight': 5,
    'getHealth': 1,
    'getVersion': 60,  # 1 минута
    'getIdentity': 60,
    'getVoteAccounts': 30,
    'getLeaderSchedule': 30,
}

# Методы, которые НЕ кэшируются (real-time данные)
NON_CACHEABLE_METHODS = {
    'getBlock',
    'getTransaction',
    'getSignaturesForAddress',
    'getAccountInfo',
    'getMultipleAccounts',
    'getProgramAccounts',
    'getTokenAccountsByOwner',
    'getTokenAccountsByDelegate',
    'getTokenLargestAccounts',
    'getTokenSupply',
    'getTokenAccountBalance',
}

@app.on_event("startup")
async def startup_event():
    """Инициализация при запуске"""
    global redis_client
    try:
        redis_client = redis.from_url(REDIS_URL)
        await redis_client.ping()
        logger.info("✅ Redis подключен")
    except Exception as e:
        logger.warning(f"⚠️ Redis недоступен: {e}")
        redis_client = None
    
    logger.info(f"🚀 RPC Proxy запущен, проксируем: {RPC_URL}")

@app.on_event("shutdown")
async def shutdown_event():
    """Очистка при остановке"""
    await client.aclose()
    if redis_client:
        await redis_client.aclose()
    logger.info("🛑 RPC Proxy остановлен")

async def get_from_cache(key: str) -> Optional[Dict]:
    """Получить данные из кэша"""
    if not redis_client:
        return None
    
    try:
        data = await redis_client.get(key)
        if data:
            return json.loads(data)
    except Exception as e:
        logger.debug(f"Ошибка чтения из кэша: {e}")
    
    return None

async def set_cache(key: str, data: Dict, ttl: int):
    """Сохранить данные в кэш"""
    if not redis_client:
        return
    
    try:
        await redis_client.setex(key, ttl, json.dumps(data))
    except Exception as e:
        logger.debug(f"Ошибка записи в кэш: {e}")

def generate_cache_key(method: str, params: List) -> str:
    """Генерировать ключ кэша"""
    params_str = json.dumps(params, sort_keys=True)
    return f"solana:{method}:{hash(params_str)}"

async def make_rpc_call(method: str, params: List = None) -> Dict:
    """Выполнить RPC вызов"""
    try:
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": method,
            "params": params or []
        }
        
        response = await client.post(RPC_URL, json=payload)
        result = response.json()
        
        if "error" in result:
            logger.error(f"RPC ошибка {method}: {result['error']}")
            return {"error": result["error"]}
        
        return result.get("result", {})
        
    except Exception as e:
        logger.error(f"Ошибка RPC вызова {method}: {e}")
        return {"error": str(e)}

@app.post("/")
async def proxy_rpc(request: Request):
    """Прокси RPC запросов"""
    try:
        body = await request.json()
        method = body.get("method")
        params = body.get("params", [])
        
        if not method:
            raise HTTPException(status_code=400, detail="Method is required")
        
        # Проверяем кэш для кэшируемых методов
        if method in CACHEABLE_METHODS:
            cache_key = generate_cache_key(method, params)
            cached_result = await get_from_cache(cache_key)
            
            if cached_result:
                logger.debug(f"📦 Кэш HIT для {method}")
                return JSONResponse({
                    "jsonrpc": "2.0",
                    "id": body.get("id", 1),
                    "result": cached_result
                })
        
        # Выполняем RPC вызов
        logger.info(f"🌐 RPC вызов: {method}")
        result = await make_rpc_call(method, params)
        
        # Сохраняем в кэш если нужно
        if method in CACHEABLE_METHODS and "error" not in result:
            cache_key = generate_cache_key(method, params)
            ttl = CACHEABLE_METHODS[method]
            await set_cache(cache_key, result, ttl)
            logger.debug(f"💾 Сохранено в кэш: {method} (TTL: {ttl}s)")
        
        return JSONResponse({
            "jsonrpc": "2.0",
            "id": body.get("id", 1),
            "result": result
        })
        
    except Exception as e:
        logger.error(f"Ошибка прокси: {e}")
        return JSONResponse({
            "jsonrpc": "2.0",
            "id": body.get("id", 1),
            "error": {"code": -32603, "message": str(e)}
        }, status_code=500)

@app.get("/health")
async def health_check():
    """Проверка здоровья прокси"""
    try:
        # Проверяем подключение к Solana RPC
        result = await make_rpc_call("getHealth")
        
        redis_status = "connected" if redis_client else "disconnected"
        
        return JSONResponse({
            "status": "healthy",
            "solana_rpc": "connected" if "error" not in result else "error",
            "redis": redis_status,
            "timestamp": datetime.now().isoformat()
        })
        
    except Exception as e:
        return JSONResponse({
            "status": "unhealthy",
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        }, status_code=500)

@app.get("/stats")
async def get_stats():
    """Статистика прокси"""
    try:
        # Получаем базовую информацию о сети
        slot_result = await make_rpc_call("getSlot")
        epoch_result = await make_rpc_call("getEpochInfo")
        
        stats = {
            "current_slot": slot_result.get("result", 0) if "error" not in slot_result else 0,
            "epoch": epoch_result.get("epoch", 0) if "error" not in epoch_result else 0,
            "rpc_url": RPC_URL,
            "cache_enabled": redis_client is not None,
            "cacheable_methods": list(CACHEABLE_METHODS.keys()),
            "non_cacheable_methods": list(NON_CACHEABLE_METHODS),
            "timestamp": datetime.now().isoformat()
        }
        
        return JSONResponse(stats)
        
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)

@app.get("/cache/clear")
async def clear_cache():
    """Очистить кэш"""
    if not redis_client:
        return JSONResponse({"error": "Redis not available"}, status_code=500)
    
    try:
        keys = await redis_client.keys("solana:*")
        if keys:
            await redis_client.delete(*keys)
        
        return JSONResponse({
            "message": f"Cleared {len(keys)} cache entries",
            "timestamp": datetime.now().isoformat()
        })
        
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)

if __name__ == "__main__":
    # Настройка логирования
    logger.add("/app/logs/rpc_proxy.log", rotation="1 day", retention="7 days")
    
    # Запуск сервера
    port = int(os.getenv('PROXY_PORT', 8080))
    host = os.getenv('PROXY_HOST', '0.0.0.0')
    
    logger.info(f"🚀 Запуск RPC Proxy на {host}:{port}")
    uvicorn.run(app, host=host, port=port, log_level="info")
