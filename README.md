# 🎯 Solana Network Explorer

Профессиональный мониторинг сети Solana с функциями официального block explorer в реальном времени.

## ✨ Основные возможности

### 🔴 Real-time мониторинг
- **Live обновления** каждые 2 секунды через WebSocket
- **Real-time транзакции** с мгновенным отображением
- **Live индикаторы** состояния сети
- **Автоматическое переподключение** при потере связи

### 📊 Network Analytics
- **TPS (Transactions Per Second)** - Производительность сети
- **Block Time** - Среднее время создания блоков
- **Memory Pool** - Анализ ожидающих транзакций
- **Network Health** - Мониторинг состояния сети
- **Validator Statistics** - Статистика валидаторов

### 🔍 Account Explorer
- **Поиск аккаунтов** по адресу
- **Balance tracking** - Отслеживание балансов SOL
- **Account details** - Детальная информация об аккаунтах
- **Transaction history** - История транзакций

### 📈 Advanced Charts
- **Historical data** - Данные за 1ч, 1д, 1н, 1м, 1г
- **Real-time graphs** - Графики в реальном времени
- **Interactive charts** - Интерактивные графики с ApexCharts
- **Multiple timeframes** - Различные временные периоды

### 🛡️ Validator Monitoring
- **Active validators** - Количество активных валидаторов
- **Network participation** - Участие в сети
- **Performance metrics** - Метрики производительности
- **Health indicators** - Индикаторы здоровья

## 🚀 Быстрый старт

### 1. Клонирование и настройка
```bash
git clone <repository-url>
cd solanamev
cp env.example .env
```

### 2. Запуск Docker контейнеров
```bash
./start-docker.sh
```

### 3. Запуск Solana Explorer
```bash
python real_dashboard.py
```

### 4. Открытие в браузере
```
http://localhost:8081
```

## 📡 API Endpoints

### Основные endpoints
- `GET /` - Главная страница explorer
- `GET /api/stats` - Полная статистика сети
- `GET /api/network-info` - Информация о сети
- `GET /api/health` - Health метрики

### Блоки и транзакции
- `GET /api/blocks` - Список последних блоков
- `GET /api/block/{slot}` - Детали конкретного блока
- `GET /api/memory-pool-detailed` - Детали memory pool

### Валидаторы и supply
- `GET /api/validators` - Информация о валидаторах
- `GET /api/supply` - Информация о supply SOL
- `GET /api/account/{address}` - Информация об аккаунте

### Исторические данные
- `GET /api/historical-data/{period}` - Данные за период
  - `1h` - 1 час
  - `1d` - 1 день
  - `1w` - 1 неделя
  - `1m` - 1 месяц
  - `1y` - 1 год

### WebSocket
- `WS /ws` - Real-time обновления данных

## 🎨 Интерфейс

### Главная панель
- **Network Stats Cards** - Основные метрики сети
- **Validator & Supply Stats** - Статистика валидаторов и supply
- **Real-time Charts** - Графики TPS и Block Time
- **Live Transaction Feed** - Поток транзакций в реальном времени

### Account Explorer
- **Поиск аккаунтов** - Ввод адреса и получение информации
- **Balance display** - Отображение баланса в SOL и lamports
- **Account details** - Детальная информация об аккаунте

### Block Explorer
- **Recent Blocks** - Таблица последних блоков
- **Block Details** - Модальное окно с деталями блока
- **Transaction details** - Информация о транзакциях в блоке

### Memory Pool
- **Real-time monitoring** - Мониторинг пула транзакций
- **Transaction types** - Группировка по типам транзакций
- **Status tracking** - Отслеживание статусов транзакций

## 🔧 Технические детали

### Архитектура
- **Backend**: FastAPI с WebSocket поддержкой
- **Frontend**: HTML5 + JavaScript + TailwindCSS
- **Charts**: ApexCharts для интерактивных графиков
- **Real-time**: WebSocket для live обновлений

### Мониторинг
- **Solana RPC** - Подключение к Solana сети
- **Testnet support** - Поддержка тестовой сети
- **Error handling** - Обработка ошибок и переподключение
- **Logging** - Подробное логирование всех операций

### Производительность
- **Caching** - Кэширование данных для быстрого доступа
- **Optimized queries** - Оптимизированные RPC запросы
- **Efficient updates** - Эффективные обновления данных
- **Memory management** - Управление памятью и ограничение кэша

## 🐳 Docker

### Контейнеры
- **solana-testnet** - Локальная тестовая сеть Solana
- **rpc-proxy** - Прокси для RPC запросов
- **dashboard** - Web интерфейс explorer

### Запуск
```bash
# Запуск всех контейнеров
docker-compose -f docker-compose.testnet.yml up -d

# Запуск только dashboard
docker-compose -f docker-compose.proxy.yml up -d
```

## 📊 Метрики

### Network Metrics
- **Current Slot** - Текущий слот блокчейна
- **Epoch** - Текущая эпоха
- **TPS** - Транзакции в секунду
- **Block Time** - Время создания блока
- **Memory Pool Size** - Размер пула транзакций

### Validator Metrics
- **Active Validators** - Количество активных валидаторов
- **Network Participation** - Участие в сети (%)
- **Total Validators** - Общее количество валидаторов
- **Delinquent Validators** - Неактивные валидаторы

### Supply Metrics
- **Total Supply** - Общий supply SOL
- **Circulating Supply** - Обращающийся supply
- **Non-circulating Supply** - Нераспределенный supply
- **Inflation Rate** - Уровень инфляции

### Health Metrics
- **Network Uptime** - Время работы сети
- **Latency** - Задержка сети
- **Error Rate** - Частота ошибок
- **Connection Status** - Статус подключения

## 🔍 Использование

### Поиск аккаунта
1. Введите адрес Solana аккаунта в поле поиска
2. Нажмите "Search" или Enter
3. Просмотрите детальную информацию об аккаунте

### Просмотр блока
1. Найдите блок в таблице "Recent Blocks"
2. Нажмите "Details" для просмотра деталей
3. Изучите транзакции в блоке

### Анализ графиков
1. Выберите временной период (1ч, 1д, 1н, 1м, 1г)
2. Переключитесь в "Real-time" режим для live данных
3. Изучите тренды производительности

## 🛠️ Разработка

### Установка зависимостей
```bash
pip install -r requirements.txt
```

### Запуск в режиме разработки
```bash
python real_dashboard.py
```

### Структура проекта
```
solanamev/
├── docker/                    # Docker конфигурации
│   ├── rpc-proxy/            # RPC прокси
│   └── solana-testnet/       # Локальный testnet
├── templates/                # HTML шаблоны
│   └── real_dashboard.html   # Главный интерфейс
├── logs/                     # Логи приложения
├── real_dashboard.py         # FastAPI приложение
├── simple_real_monitor.py    # Solana монитор
├── utils.py                  # Утилиты
└── requirements.txt          # Python зависимости
```

## 📝 Логирование

Логи сохраняются в директории `logs/`:
- `real_dashboard.log` - Логи web приложения
- `simple_real_monitor.log` - Логи монитора Solana

## 🎯 Особенности

### Real-time функции
- **WebSocket соединение** для мгновенных обновлений
- **Live индикаторы** состояния сети
- **Автоматическое переподключение** при сбоях
- **Real-time транзакции** с анимацией

### Профессиональный интерфейс
- **Современный дизайн** в стиле Solana
- **Responsive layout** для всех устройств
- **Интерактивные элементы** с анимациями
- **Цветовая схема Solana** (фиолетовый/зеленый)

### Аналитика
- **Исторические данные** с различными периодами
- **Интерактивные графики** с зумом и навигацией
- **Детальная статистика** по всем аспектам сети
- **Экспорт данных** (планируется)

## 🔮 Планы развития

- [ ] **NFT Explorer** - Просмотр NFT коллекций
- [ ] **DeFi Analytics** - Анализ DeFi протоколов
- [ ] **Token Tracker** - Отслеживание токенов
- [ ] **Validator Leaderboard** - Рейтинг валидаторов
- [ ] **Mobile App** - Мобильное приложение
- [ ] **API Documentation** - Swagger документация
- [ ] **Alerts System** - Система уведомлений
- [ ] **Data Export** - Экспорт данных

## 📄 Лицензия

MIT License - свободное использование и модификация.

---

**🎯 Solana Network Explorer** - Профессиональный мониторинг сети Solana в реальном времени!