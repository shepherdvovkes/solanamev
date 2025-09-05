# Solana MEV Dashboard - Database-Powered System

Полноценная система мониторинга Solana блокчейна с базой данных PostgreSQL, сбором данных в реальном времени, валидацией и восстановлением данных.

## 🎯 Основные возможности

### 📊 База данных PostgreSQL
- **Полная схема данных** для всех метрик Solana
- **Автоматическая валидация** данных при записи
- **Индексы для производительности** и быстрых запросов
- **Автоматическая очистка** старых данных
- **Резервное копирование** и восстановление

### 📡 Сбор данных в реальном времени
- **Непрерывный сбор** данных из Solana блокчейна
- **Батчевая обработка** для оптимизации производительности
- **Автоматическое восстановление** при сбоях
- **Мониторинг состояния** сборщика

### 🛡️ Валидация и исправление данных
- **Статистическая валидация** на основе исторических данных
- **Автоматическое исправление** некорректных данных
- **Предотвращение повреждения** базы данных
- **Логирование всех изменений**

### 🔧 Обработка ошибок и восстановление
- **Circuit Breaker** для предотвращения каскадных сбоев
- **Автоматическое восстановление** соединений
- **Мониторинг системы** в реальном времени
- **Детальное логирование** ошибок

## 🚀 Быстрый старт

### 1. Установка зависимостей

```bash
# Установка Python зависимостей
pip install -r requirements.txt

# Запуск базы данных и Redis через Docker
docker-compose -f docker-compose.database.yml up -d
```

### 2. Настройка окружения

```bash
# Копируем файл конфигурации
cp env.example .env

# Редактируем настройки (опционально)
nano .env
```

### 3. Запуск системы

```bash
# Запуск полной системы
python start_database_system.py
```

## 📋 Структура системы

```
solanamev/
├── database_schema.sql          # Схема базы данных
├── database_init.sql            # Инициализация БД
├── database.py                  # Модуль работы с БД
├── data_collector.py            # Сборщик данных
├── data_validator.py            # Валидация данных
├── error_handler.py             # Обработка ошибок
├── database_dashboard.py        # Dashboard с БД
├── start_database_system.py     # Запуск системы
├── docker-compose.database.yml  # Docker для БД
└── DATABASE_SYSTEM_README.md    # Эта документация
```

## 🗄️ Схема базы данных

### Основные таблицы:

- **network_stats** - Статистика сети (слот, эпоха, TPS, время блока)
- **validator_stats** - Информация о валидаторах
- **supply_stats** - Статистика supply SOL
- **network_health** - Метрики здоровья сети
- **blocks** - Данные о блоках
- **transactions** - Транзакции
- **memory_pool** - Memory pool транзакции
- **accounts** - Информация об аккаунтах
- **historical_data** - Исторические данные для графиков

### Системные таблицы:

- **data_validation_log** - Лог валидации данных
- **system_health** - Мониторинг системы

## 🔧 API Endpoints

### Основные API:
- `GET /api/stats` - Текущая статистика
- `GET /api/blocks` - Последние блоки
- `GET /api/block/{slot}` - Детали блока
- `GET /api/memory-pool-detailed` - Memory pool
- `GET /api/historical-data/{period}` - Исторические данные
- `GET /api/network-info` - Информация о сети
- `GET /api/validators` - Валидаторы
- `GET /api/supply` - Supply SOL
- `GET /api/account/{address}` - Информация об аккаунте
- `GET /api/health` - Health метрики

### Системные API:
- `GET /api/system/status` - Статус системы
- `POST /api/system/cleanup` - Очистка старых данных

## 🛡️ Валидация данных

### Автоматическая валидация:
- **TPS**: 0-10000 (предупреждение >5000)
- **Block time**: 0.1-10.0 секунд
- **Slot**: неотрицательные значения
- **Validators**: логическая согласованность
- **Supply**: неотрицательные значения
- **Health metrics**: корректные диапазоны

### Статистическая валидация:
- **Z-score анализ** для выявления выбросов
- **Исторические данные** для сравнения
- **Автоматическое исправление** некорректных значений

## 🔄 Восстановление системы

### Автоматическое восстановление:
- **Соединение с БД** при разрыве
- **Повторные попытки** с экспоненциальной задержкой
- **Circuit Breaker** для предотвращения перегрузки
- **Исправление поврежденных данных**

### Мониторинг:
- **Health checks** каждые 30 секунд
- **Статистика ошибок** в реальном времени
- **Алерты** при критических ошибках

## 📊 Мониторинг и логирование

### Логи:
- `logs/system.log` - Общие логи системы
- `logs/database.log` - Логи базы данных
- `logs/data_collector.log` - Логи сборщика
- `logs/error_handler.log` - Логи ошибок

### Метрики:
- Количество собранных данных
- Статистика ошибок
- Производительность системы
- Состояние базы данных

## 🐳 Docker Compose

### Запуск инфраструктуры:

```bash
# Запуск PostgreSQL, Redis и PgAdmin
docker-compose -f docker-compose.database.yml up -d

# Проверка статуса
docker-compose -f docker-compose.database.yml ps

# Остановка
docker-compose -f docker-compose.database.yml down
```

### Доступ к сервисам:
- **PostgreSQL**: localhost:5432
- **Redis**: localhost:6379
- **PgAdmin**: http://localhost:8080

## ⚙️ Конфигурация

### Переменные окружения (.env):

```bash
# База данных
DB_HOST=localhost
DB_PORT=5432
DB_NAME=solana_dashboard
DB_USER=solana_app_user
DB_PASSWORD=app_password_2024

# Сбор данных
COLLECTION_INTERVAL=2
BATCH_SIZE=10
MAX_RETRIES=3

# Dashboard
DASHBOARD_PORT=8082
DASHBOARD_HOST=0.0.0.0

# Обработка ошибок
ERROR_MONITORING_INTERVAL=60
MAX_RECOVERY_ATTEMPTS=5
```

## 🔍 Отладка и диагностика

### Проверка состояния системы:

```bash
# Статус системы
curl http://localhost:8082/api/system/status

# Health check
curl http://localhost:8082/api/health

# Статистика ошибок
curl http://localhost:8082/api/system/status | jq '.dashboard'
```

### Логи в реальном времени:

```bash
# Системные логи
tail -f logs/system.log

# Логи базы данных
tail -f logs/database.log

# Логи сборщика
tail -f logs/data_collector.log
```

## 🚨 Устранение неполадок

### Проблемы с базой данных:
1. Проверьте статус PostgreSQL: `docker-compose -f docker-compose.database.yml ps`
2. Проверьте логи: `docker-compose -f docker-compose.database.yml logs postgres`
3. Перезапустите БД: `docker-compose -f docker-compose.database.yml restart postgres`

### Проблемы со сбором данных:
1. Проверьте соединение с Solana RPC
2. Проверьте логи сборщика: `tail -f logs/data_collector.log`
3. Проверьте статус системы: `curl http://localhost:8082/api/system/status`

### Проблемы с валидацией:
1. Проверьте логи валидации в БД
2. Запустите очистку данных: `curl -X POST http://localhost:8082/api/system/cleanup`
3. Проверьте статистику ошибок

## 📈 Производительность

### Оптимизация:
- **Индексы** на часто используемые поля
- **Батчевая обработка** данных
- **Connection pooling** для БД
- **Кэширование** в Redis (опционально)

### Мониторинг производительности:
- Время выполнения запросов
- Использование памяти
- Количество соединений с БД
- Статистика ошибок

## 🔐 Безопасность

### Рекомендации:
- Измените пароли по умолчанию
- Используйте SSL для соединений с БД
- Ограничьте доступ к API
- Регулярно обновляйте зависимости

## 📚 Дополнительные ресурсы

- [PostgreSQL Documentation](https://www.postgresql.org/docs/)
- [AsyncPG Documentation](https://magicstack.github.io/asyncpg/)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Solana RPC Documentation](https://docs.solana.com/developing/clients/jsonrpc-api)

## 🤝 Поддержка

При возникновении проблем:
1. Проверьте логи системы
2. Проверьте статус всех сервисов
3. Обратитесь к разделу "Устранение неполадок"
4. Создайте issue с подробным описанием проблемы

---

**Версия системы**: 2.0.0  
**Дата обновления**: 2024  
**Совместимость**: Python 3.8+, PostgreSQL 13+, Redis 6+
