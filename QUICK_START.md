# 🚀 Быстрый запуск Solana MEV Dashboard с базой данных

## Шаг 1: Запуск базы данных

```bash
# Запуск PostgreSQL, Redis и PgAdmin
docker-compose -f docker-compose.database.yml up -d

# Проверка статуса
docker-compose -f docker-compose.database.yml ps
```

## Шаг 2: Установка зависимостей

```bash
# Установка Python пакетов
pip install -r requirements.txt
```

## Шаг 3: Настройка окружения

```bash
# Копирование конфигурации
cp env.example .env

# Редактирование настроек (опционально)
nano .env
```

## Шаг 4: Инициализация базы данных

```bash
# Инициализация схемы и данных
python init_database.py
```

## Шаг 5: Проверка системы

```bash
# Проверка всех компонентов
python check_system.py
```

## Шаг 6: Запуск системы

```bash
# Запуск полной системы
python start_database_system.py
```

## 🌐 Доступ к сервисам

- **Dashboard**: http://localhost:8082
- **PgAdmin**: http://localhost:8080 (admin@solana-dashboard.com / admin_password_2024)
- **PostgreSQL**: localhost:5432
- **Redis**: localhost:6379

## 🛑 Остановка системы

```bash
# Остановка приложения (Ctrl+C)
# Остановка базы данных
docker-compose -f docker-compose.database.yml down
```

## 🔧 Устранение неполадок

### Проблемы с базой данных:
```bash
# Перезапуск PostgreSQL
docker-compose -f docker-compose.database.yml restart postgres

# Проверка логов
docker-compose -f docker-compose.database.yml logs postgres
```

### Проблемы с Python:
```bash
# Проверка зависимостей
pip list | grep -E "(asyncpg|fastapi|uvicorn)"

# Переустановка зависимостей
pip install -r requirements.txt --force-reinstall
```

### Проверка системы:
```bash
# Полная проверка
python check_system.py

# Проверка API
curl http://localhost:8082/api/health
```

## 📊 Мониторинг

### Логи:
```bash
# Системные логи
tail -f logs/system.log

# Логи базы данных
tail -f logs/database.log

# Логи сборщика
tail -f logs/data_collector.log
```

### Статус системы:
```bash
# API статус
curl http://localhost:8082/api/system/status | jq

# Health check
curl http://localhost:8082/api/health | jq
```

## 🎯 Что дальше?

1. **Настройте мониторинг** - добавьте алерты для критических ошибок
2. **Настройте резервное копирование** - регулярно создавайте бэкапы БД
3. **Оптимизируйте производительность** - настройте индексы и кэширование
4. **Добавьте аутентификацию** - защитите API endpoints
5. **Масштабируйте систему** - добавьте больше сборщиков данных

---

**Готово!** 🎉 Ваша система Solana MEV Dashboard с базой данных готова к работе!
