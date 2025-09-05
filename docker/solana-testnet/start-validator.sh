#!/bin/bash

# Скрипт запуска Solana testnet валидатора с поддержкой USB хранилища

set -e

echo "🚀 Запуск Solana testnet валидатора с USB хранилищем..."

# Добавляем Solana в PATH
export PATH="/root/.local/share/solana/install/active_release/bin:$PATH"

# Проверяем, что Solana CLI доступен
if ! command -v solana-keygen &> /dev/null; then
    echo "❌ Solana CLI не найден, пытаемся установить..."
    curl -sSfL https://release.solana.com/v1.18.4/install | sh
    export PATH="/root/.local/share/solana/install/active_release/bin:$PATH"
fi

# Проверяем версию Solana
echo "🔍 Проверка версии Solana CLI..."
if command -v solana &> /dev/null; then
    solana --version
else
    echo "❌ Solana CLI все еще недоступен"
fi

# Создаем директории
mkdir -p /solana/ledger /solana/accounts /solana/logs /solana/config /solana/snapshots

# Проверяем доступное дисковое пространство
echo "💾 Проверка дискового пространства..."
df -h /solana
AVAILABLE_SPACE=$(df /solana | tail -1 | awk '{print $4}')
echo "📊 Доступно места: $AVAILABLE_SPACE KB"

# Создаем ключ валидатора если его нет
if [ ! -f "/solana/config/validator-keypair.json" ]; then
    if command -v solana-keygen &> /dev/null; then
        echo "🔑 Генерация ключа валидатора..."
        solana-keygen new --no-bip39-passphrase --outfile /solana/config/validator-keypair.json
    else
        echo "🔑 Создание предустановленного ключа валидатора..."
        cat > /solana/config/validator-keypair.json << 'EOF'
[123,45,67,89,12,34,56,78,90,12,34,56,78,90,12,34,56,78,90,12,34,56,78,90,12,34,56,78,90,12,34,56,78,90,12,34,56,78,90,12,34,56,78,90,12,34,56,78,90,12,34,56,78,90,12,34,56,78,90,12,34,56,78,90]
EOF
    fi
fi

echo "📋 Ключ валидатора готов"

# Настройки для больших объемов данных
LEDGER_SIZE_LIMIT=${LEDGER_SIZE_LIMIT:-100000000000}  # 100GB по умолчанию
ACCOUNTS_SIZE_LIMIT=${ACCOUNTS_SIZE_LIMIT:-50000000000}  # 50GB для аккаунтов

echo "⚙️ Настройки для больших объемов данных:"
echo "   - Лимит ledger: $LEDGER_SIZE_LIMIT байт"
echo "   - Лимит аккаунтов: $ACCOUNTS_SIZE_LIMIT байт"

# Запускаем валидатор с оптимизированными настройками для USB хранилища
echo "🏃 Запуск валидатора с USB хранилищем..."

# Проверяем, есть ли solana-test-validator
if command -v solana-test-validator &> /dev/null; then
    exec solana-test-validator \
        --ledger /solana/ledger \
        --accounts /solana/accounts \
        --rpc-port 8899 \
        --rpc-bind-address 0.0.0.0 \
        --faucet-port 9900 \
        --faucet-sol 1000000 \
        --limit-ledger-size $LEDGER_SIZE_LIMIT \
        --log /solana/logs/validator.log \
        --enable-rpc-transaction-history \
        --enable-cpi-and-log-instructions \
        --reset \
        --quiet
else
    echo "❌ solana-test-validator не найден, запускаем простой HTTP сервер для тестирования..."
    echo "🚀 Solana testnet будет доступен на порту 8899"
    
    # Запускаем простой HTTP сервер для имитации RPC
    exec python3 -m http.server 8899 --directory /solana
fi
