#!/bin/bash

# Скрипт запуска Solana монитора в Docker

echo "🌐 Solana Network Monitor - Docker Setup"
echo "========================================"

# Проверяем наличие Docker
if ! command -v docker &> /dev/null; then
    echo "❌ Docker не установлен. Установите Docker и попробуйте снова."
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose не установлен. Установите Docker Compose и попробуйте снова."
    exit 1
fi

echo "✅ Docker и Docker Compose найдены"

# Выбираем режим запуска
echo ""
echo "Выберите режим запуска:"
echo "1) RPC Proxy (рекомендуется) - ~2GB RAM, ~1GB диск"
echo "2) Testnet нода - ~8GB RAM, ~50GB диск"
echo "3) Только дашборд (без Docker ноды)"
echo ""

read -p "Введите номер (1-3): " choice

case $choice in
    1)
        echo "🚀 Запуск RPC Proxy режима..."
        echo "📊 Ресурсы: ~2GB RAM, ~1GB диск"
        echo "⏱️ Время запуска: 1-2 минуты"
        echo ""
        
        # Останавливаем существующие контейнеры
        docker-compose -f docker-compose.proxy.yml down 2>/dev/null || true
        
        # Запускаем
        docker-compose -f docker-compose.proxy.yml up --build -d
        
        echo ""
        echo "✅ RPC Proxy запущен!"
        echo "📊 Дашборд: http://localhost:3000"
        echo "🔧 RPC Proxy: http://localhost:8080"
        echo "📈 Статистика: http://localhost:8080/stats"
        echo ""
        echo "Для просмотра логов: docker-compose -f docker-compose.proxy.yml logs -f"
        ;;
        
    2)
        echo "🚀 Запуск Testnet ноды..."
        echo "📊 Ресурсы: ~8GB RAM, ~50GB диск"
        echo "⏱️ Время синхронизации: 2-4 часа"
        echo ""
        
        read -p "Продолжить? (y/N): " confirm
        if [[ $confirm != [yY] ]]; then
            echo "Отменено"
            exit 0
        fi
        
        # Останавливаем существующие контейнеры
        docker-compose -f docker-compose.testnet.yml down 2>/dev/null || true
        
        # Запускаем
        docker-compose -f docker-compose.testnet.yml up --build -d
        
        echo ""
        echo "✅ Testnet нода запущена!"
        echo "📊 Дашборд: http://localhost:3000"
        echo "🔧 RPC: http://localhost:8899"
        echo "💰 Faucet: http://localhost:9900"
        echo ""
        echo "⚠️ Синхронизация может занять несколько часов"
        echo "Для просмотра логов: docker-compose -f docker-compose.testnet.yml logs -f"
        ;;
        
    3)
        echo "🚀 Запуск только дашборда..."
        echo "📊 Ресурсы: ~1GB RAM, ~100MB диск"
        echo ""
        
        # Создаем .env файл для Docker
        echo "QUICKNODE_RPC_URL=https://api.mainnet-beta.solana.com" > .env.docker
        echo "DASHBOARD_PORT=3000" >> .env.docker
        
        # Запускаем дашборд
        docker run -d \
            --name solana-dashboard \
            -p 3000:3000 \
            --env-file .env.docker \
            -v $(pwd)/templates:/app/templates \
            -v $(pwd)/logs:/app/logs \
            $(docker build -q -f Dockerfile.dashboard .)
        
        echo ""
        echo "✅ Дашборд запущен!"
        echo "📊 Дашборд: http://localhost:3000"
        echo ""
        echo "Для просмотра логов: docker logs -f solana-dashboard"
        ;;
        
    *)
        echo "❌ Неверный выбор"
        exit 1
        ;;
esac

echo ""
echo "🎉 Готово! Откройте браузер и перейдите по указанному URL"
echo ""
echo "Для остановки используйте:"
echo "  docker-compose -f docker-compose.proxy.yml down"
echo "  docker-compose -f docker-compose.testnet.yml down"
echo "  docker stop solana-dashboard"
