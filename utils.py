"""
Утилиты для анализа данных Solana
"""

import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import asyncio
import httpx
from loguru import logger

class SolanaAnalyzer:
    """Класс для анализа данных Solana"""
    
    def __init__(self, rpc_url: str):
        self.rpc_url = rpc_url
        self.client = httpx.AsyncClient(timeout=30.0)
    
    async def get_account_info(self, address: str) -> Optional[Dict]:
        """Получить информацию об аккаунте"""
        try:
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getAccountInfo",
                "params": [
                    address,
                    {"encoding": "base64"}
                ]
            }
            
            response = await self.client.post(self.rpc_url, json=payload)
            result = response.json()
            
            if "result" in result and result["result"]["value"]:
                return result["result"]["value"]
            return None
            
        except Exception as e:
            logger.error(f"Ошибка получения информации об аккаунте {address}: {e}")
            return None
    
    async def get_token_accounts(self, owner: str) -> List[Dict]:
        """Получить токен аккаунты владельца"""
        try:
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getTokenAccountsByOwner",
                "params": [
                    owner,
                    {"programId": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"},
                    {"encoding": "jsonParsed"}
                ]
            }
            
            response = await self.client.post(self.rpc_url, json=payload)
            result = response.json()
            
            if "result" in result:
                return result["result"]["value"]
            return []
            
        except Exception as e:
            logger.error(f"Ошибка получения токен аккаунтов для {owner}: {e}")
            return []
    
    async def get_signature_status(self, signature: str) -> Optional[Dict]:
        """Получить статус подписи транзакции"""
        try:
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getSignatureStatuses",
                "params": [
                    [signature],
                    {"searchTransactionHistory": True}
                ]
            }
            
            response = await self.client.post(self.rpc_url, json=payload)
            result = response.json()
            
            if "result" in result and result["result"]["value"]:
                return result["result"]["value"][0]
            return None
            
        except Exception as e:
            logger.error(f"Ошибка получения статуса подписи {signature}: {e}")
            return None
    
    async def get_slot_leader(self, slot: int) -> Optional[str]:
        """Получить лидера слота"""
        try:
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getSlotLeader",
                "params": [slot]
            }
            
            response = await self.client.post(self.rpc_url, json=payload)
            result = response.json()
            
            if "result" in result:
                return result["result"]
            return None
            
        except Exception as e:
            logger.error(f"Ошибка получения лидера слота {slot}: {e}")
            return None
    
    async def get_vote_accounts(self) -> Dict:
        """Получить информацию о валидаторах"""
        try:
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getVoteAccounts"
            }
            
            response = await self.client.post(self.rpc_url, json=payload)
            result = response.json()
            
            if "result" in result:
                return result["result"]
            return {}
            
        except Exception as e:
            logger.error(f"Ошибка получения информации о валидаторах: {e}")
            return {}
    
    async def analyze_transaction_patterns(self, signatures: List[str]) -> Dict:
        """Анализ паттернов транзакций"""
        patterns = {
            "total": len(signatures),
            "successful": 0,
            "failed": 0,
            "avg_processing_time": 0,
            "common_programs": {},
            "fee_distribution": []
        }
        
        processing_times = []
        
        for signature in signatures[:100]:  # Ограничиваем для производительности
            try:
                status = await self.get_signature_status(signature)
                if status:
                    if status.get("err") is None:
                        patterns["successful"] += 1
                    else:
                        patterns["failed"] += 1
                    
                    # Анализ времени обработки
                    if status.get("confirmationStatus") == "finalized":
                        # Здесь можно добавить логику расчета времени обработки
                        pass
                        
            except Exception as e:
                logger.debug(f"Ошибка анализа транзакции {signature}: {e}")
                continue
        
        patterns["success_rate"] = (
            patterns["successful"] / patterns["total"] * 100 
            if patterns["total"] > 0 else 0
        )
        
        return patterns
    
    async def get_network_performance_metrics(self) -> Dict:
        """Получить метрики производительности сети"""
        try:
            # Получаем информацию о валидаторах
            vote_accounts = await self.get_vote_accounts()
            
            # Получаем текущий слот
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getSlot"
            }
            
            response = await self.client.post(self.rpc_url, json=payload)
            result = response.json()
            current_slot = result.get("result", 0)
            
            # Получаем информацию об эпохе
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getEpochInfo"
            }
            
            response = await self.client.post(self.rpc_url, json=payload)
            result = response.json()
            epoch_info = result.get("result", {})
            
            metrics = {
                "current_slot": current_slot,
                "epoch": epoch_info.get("epoch", 0),
                "slot_index": epoch_info.get("slotIndex", 0),
                "slots_in_epoch": epoch_info.get("slotsInEpoch", 0),
                "total_validators": len(vote_accounts.get("current", [])),
                "delinquent_validators": len(vote_accounts.get("delinquent", [])),
                "timestamp": datetime.now().isoformat()
            }
            
            return metrics
            
        except Exception as e:
            logger.error(f"Ошибка получения метрик производительности: {e}")
            return {}
    
    async def close(self):
        """Закрыть HTTP клиент"""
        await self.client.aclose()

class TransactionTracker:
    """Класс для отслеживания транзакций"""
    
    def __init__(self):
        self.tracked_transactions: Dict[str, Dict] = {}
        self.completed_transactions: List[Dict] = []
    
    def add_transaction(self, signature: str, metadata: Dict = None):
        """Добавить транзакцию для отслеживания"""
        self.tracked_transactions[signature] = {
            "signature": signature,
            "added_at": datetime.now(),
            "status": "pending",
            "metadata": metadata or {}
        }
    
    def update_transaction(self, signature: str, status: str, details: Dict = None):
        """Обновить статус транзакции"""
        if signature in self.tracked_transactions:
            self.tracked_transactions[signature]["status"] = status
            self.tracked_transactions[signature]["updated_at"] = datetime.now()
            
            if details:
                self.tracked_transactions[signature]["details"] = details
            
            # Если транзакция завершена, перемещаем в completed
            if status in ["confirmed", "finalized", "failed"]:
                completed_tx = self.tracked_transactions.pop(signature)
                self.completed_transactions.append(completed_tx)
                
                # Ограничиваем размер списка завершенных транзакций
                if len(self.completed_transactions) > 1000:
                    self.completed_transactions = self.completed_transactions[-1000:]
    
    def get_tracking_stats(self) -> Dict:
        """Получить статистику отслеживания"""
        pending = len([tx for tx in self.tracked_transactions.values() 
                      if tx["status"] == "pending"])
        confirmed = len([tx for tx in self.completed_transactions 
                        if tx["status"] in ["confirmed", "finalized"]])
        failed = len([tx for tx in self.completed_transactions 
                     if tx["status"] == "failed"])
        
        return {
            "pending": pending,
            "confirmed": confirmed,
            "failed": failed,
            "total_tracked": len(self.completed_transactions) + pending
        }

# Утилиты для форматирования
def format_lamports(lamports: int) -> str:
    """Форматировать lamports в SOL"""
    sol = lamports / 1_000_000_000
    return f"{sol:.6f} SOL"

def format_timestamp(timestamp: float) -> str:
    """Форматировать timestamp в читаемый формат"""
    return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S")

def format_duration(seconds: float) -> str:
    """Форматировать длительность"""
    if seconds < 1:
        return f"{seconds * 1000:.0f}ms"
    elif seconds < 60:
        return f"{seconds:.1f}s"
    else:
        minutes = int(seconds // 60)
        remaining_seconds = seconds % 60
        return f"{minutes}m {remaining_seconds:.1f}s"

def calculate_tps(transactions: List[Dict], time_window: float = 60.0) -> float:
    """Вычислить TPS за временное окно"""
    if not transactions or time_window <= 0:
        return 0.0
    
    current_time = time.time()
    recent_txs = [
        tx for tx in transactions 
        if current_time - tx.get('timestamp', 0) <= time_window
    ]
    
    return len(recent_txs) / time_window

# Экспорт данных
def export_to_json(data: Dict, filename: str):
    """Экспортировать данные в JSON файл"""
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False, default=str)
    logger.info(f"Данные экспортированы в {filename}")

def export_to_csv(transactions: List[Dict], filename: str):
    """Экспортировать транзакции в CSV файл"""
    import csv
    
    if not transactions:
        logger.warning("Нет данных для экспорта")
        return
    
    fieldnames = transactions[0].keys()
    
    with open(filename, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(transactions)
    
    logger.info(f"Транзакции экспортированы в {filename}")
