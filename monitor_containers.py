#!/usr/bin/env python3
"""
Мониторинг состояния Docker контейнеров Solana
"""

import subprocess
import json
import time
import requests
from datetime import datetime
import os

def run_command(cmd):
    """Выполнить команду и вернуть результат"""
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        return result.stdout.strip(), result.stderr.strip(), result.returncode
    except Exception as e:
        return "", str(e), 1

def get_container_status():
    """Получить статус контейнеров"""
    cmd = "docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}' --filter 'name=solana'"
    stdout, stderr, code = run_command(cmd)
    
    if code != 0:
        return f"Ошибка получения статуса: {stderr}"
    
    return stdout

def check_solana_node():
    """Проверить состояние Solana ноды"""
    try:
        # Проверяем RPC подключение
        response = requests.post(
            "http://localhost:8899",
            json={"jsonrpc": "2.0", "id": 1, "method": "getSlot"},
            timeout=5
        )
        
        if response.status_code == 200:
            data = response.json()
            slot = data.get("result", 0)
            return f"✅ Solana нода работает, слот: {slot}"
        else:
            return f"❌ Solana нода недоступна (HTTP {response.status_code})"
            
    except Exception as e:
        return f"❌ Ошибка подключения к Solana ноде: {e}"

def check_dashboard(port, name):
    """Проверить состояние дашборда"""
    try:
        response = requests.get(f"http://localhost:{port}/api/stats", timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            stats = data.get("network_stats", {})
            slot = stats.get("current_slot", 0)
            tps = stats.get("tps", 0)
            return f"✅ {name} работает, слот: {slot}, TPS: {tps:.2f}"
        else:
            return f"❌ {name} недоступен (HTTP {response.status_code})"
            
    except Exception as e:
        return f"❌ Ошибка подключения к {name}: {e}"

def check_redis():
    """Проверить состояние Redis"""
    try:
        response = requests.get("http://localhost:6380", timeout=5)
        return "✅ Redis доступен"
    except:
        try:
            response = requests.get("http://localhost:6379", timeout=5)
            return "✅ Redis доступен (порт 6379)"
        except Exception as e:
            return f"❌ Redis недоступен: {e}"

def get_container_logs(container_name, lines=5):
    """Получить последние логи контейнера"""
    cmd = f"docker logs --tail {lines} {container_name}"
    stdout, stderr, code = run_command(cmd)
    
    if code != 0:
        return f"Ошибка получения логов: {stderr}"
    
    return stdout

def monitor_containers():
    """Основная функция мониторинга"""
    print("🔍 Мониторинг Docker контейнеров Solana")
    print("=" * 50)
    print(f"⏰ Время: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    # Статус контейнеров
    print("📦 Статус контейнеров:")
    print(get_container_status())
    print()
    
    # Проверка Solana ноды
    print("🌐 Solana нода:")
    print(check_solana_node())
    print()
    
    # Проверка дашбордов
    print("📊 Дашборды:")
    print(check_dashboard(5001, "Docker Dashboard"))
    print(check_dashboard(8080, "Local Demo Dashboard"))
    print()
    
    # Проверка Redis
    print("💾 Redis:")
    print(check_redis())
    print()
    
    # Логи контейнеров
    containers = [
        "solana-testnet-arm64",
        "solana-rpc-proxy-arm64", 
        "solana-dashboard-arm64"
    ]
    
    for container in containers:
        print(f"📋 Логи {container}:")
        logs = get_container_logs(container, 3)
        if logs and not logs.startswith("Ошибка"):
            # Показываем только последние строки
            log_lines = logs.split('\n')
            for line in log_lines[-3:]:
                if line.strip():
                    print(f"   {line}")
        else:
            print(f"   {logs}")
        print()

def continuous_monitor():
    """Непрерывный мониторинг"""
    print("🔄 Запуск непрерывного мониторинга...")
    print("Нажмите Ctrl+C для остановки")
    print()
    
    try:
        while True:
            os.system('clear')  # Очищаем экран
            monitor_containers()
            print("⏳ Обновление через 10 секунд...")
            time.sleep(10)
    except KeyboardInterrupt:
        print("\n🛑 Мониторинг остановлен")

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "--continuous":
        continuous_monitor()
    else:
        monitor_containers()
        print()
        print("💡 Для непрерывного мониторинга запустите:")
        print("   python3 monitor_containers.py --continuous")