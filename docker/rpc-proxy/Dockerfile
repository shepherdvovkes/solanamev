FROM python:3.11-slim

# Установка зависимостей
RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Установка Python зависимостей
COPY requirements.txt /app/
WORKDIR /app
RUN pip install --no-cache-dir -r requirements.txt

# Копирование кода
COPY . /app/

# Создание директорий
RUN mkdir -p /app/logs /app/cache

# Открытие портов
EXPOSE 8080 8081

# Запуск
CMD ["python", "rpc_proxy.py"]
